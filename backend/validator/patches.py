"""Áp graph patch lên graph mẫu (DD-01 mục 12).

| Luật | Nội dung |
| G01 | Patch hợp lệ JSON Schema; mẫu gốc (template_id + version) tồn tại |
| G02 | Mọi anchor / from / to / node tồn tại (trong mẫu hoặc do patch trước thêm); cạnh cần thay tồn tại |
| G03 | Tôn trọng quyền của mẫu: removable_nodes, editable_fields, id node mới bắt đầu bằng 'x_' và không trùng |
| G04 | Graph kết quả qua đủ V01–V11 (lỗi được báo bằng chính mã V..) |
| G05 | Tất định: cùng mẫu + cùng patch luôn ra cùng graph (resolved_hash) |
"""

from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass, field
from typing import Any

from .registry import Registry, default_registry
from .validate import Issue, _json_path, schema_issues, validate_graph

CUSTOM_PREFIX = "x_"


@dataclass
class PatchResult:
    graph: dict[str, Any] | None
    issues: list[Issue] = field(default_factory=list)
    resolved_hash: str | None = None


def graph_hash(graph: dict[str, Any]) -> str:
    canonical = json.dumps(graph, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class _Patcher:
    def __init__(self, graph: dict[str, Any], customization: dict[str, Any]):
        self.g = graph
        self.removable = set(customization.get("removable_nodes", []))
        self.editable = {k: set(v) for k, v in customization.get("editable_fields", {}).items()}
        self.added: set[str] = set()

    # ---- tra cứu
    def node(self, nid: str) -> dict[str, Any] | None:
        return next((n for n in self.g["nodes"] if n["id"] == nid), None)

    def body_owner(self, nid: str) -> dict[str, Any] | None:
        return next((n for n in self.g["nodes"] if n["type"] == "foreach" and nid in n["body"]), None)

    def edges_from(self, nid: str) -> list[int]:
        return [i for i, e in enumerate(self.g["edges"]) if e["from"] == nid]

    def edges_to(self, nid: str) -> list[int]:
        return [i for i, e in enumerate(self.g["edges"]) if e["to"] == nid]

    # ---- thêm node
    def _add_nodes(self, nodes: list[dict[str, Any]], near: str, path: str) -> list[Issue] | None:
        issues = []
        for j, n in enumerate(nodes):
            nid = n.get("id", "")
            if not nid.startswith(CUSTOM_PREFIX):
                msg = f"node do tenant thêm phải có id bắt đầu bằng '{CUSTOM_PREFIX}' (đang là '{nid}')"
                issues.append(Issue("G03", msg, None, f"{path}/nodes/{j}"))
            elif self.node(nid) is not None:
                issues.append(Issue("G03", f"node '{nid}' đã tồn tại", None, f"{path}/nodes/{j}"))
        if issues:
            return issues
        owner = self.body_owner(near)
        for n in nodes:
            self.g["nodes"].append(copy.deepcopy(n))
            self.added.add(n["id"])
            if owner is not None:
                owner["body"].append(n["id"])
        return None

    def _chain(self, start: str, nodes: list[dict[str, Any]], end: str | None, when: str | None) -> None:
        """Nối start → nodes[0] → … → nodes[-1] (→ end). Trong chuỗi, cạnh ra từ human_approval
        chỉ đi tiếp khi được duyệt (when=approved); bị từ chối thì item dừng ở trạng thái REJECTED."""
        ids = [n["id"] for n in nodes]
        types = {n["id"]: n.get("type") for n in nodes}
        first = {"from": start, "to": ids[0]}
        if when is not None:
            first["when"] = when
        new_edges = [first]
        for a, b in zip(ids, [*ids[1:], end], strict=True):
            if b is None:
                break
            edge = {"from": a, "to": b}
            if types[a] == "human_approval":
                edge["when"] = "approved"
            new_edges.append(edge)
        self.g["edges"].extend(new_edges)

    # ---- các phép
    def insert_between(self, op: dict[str, Any], path: str) -> list[Issue]:
        when = op.get("when")
        edges = self.g["edges"]
        matches = [i for i in self.edges_from(op["from"]) if edges[i]["to"] == op["to"] and edges[i].get("when") == when]
        if not matches:
            label = f" (when={when})" if when is not None else ""
            return [Issue("G02", f"không có cạnh '{op['from']}' → '{op['to']}'{label} để chèn vào", None, path)]
        anchor = op["to"] if self.body_owner(op["to"]) else op["from"]
        err = self._add_nodes(op["nodes"], anchor, path)
        if err:
            return err
        del self.g["edges"][matches[0]]
        self._chain(op["from"], op["nodes"], op["to"], when)
        return []

    def insert_after(self, op: dict[str, Any], path: str) -> list[Issue]:
        anchor = op["anchor"]
        if self.node(anchor) is None:
            return [Issue("G02", f"anchor '{anchor}' không tồn tại", None, path)]
        out = self.edges_from(anchor)
        if len(out) > 1:
            return [Issue("G02", f"'{anchor}' có {len(out)} nhánh ra; dùng insert_between để chỉ rõ nhánh", None, path)]
        if out:
            e = self.g["edges"][out[0]]
            return self.insert_between({"from": anchor, "to": e["to"], "when": e.get("when"), "nodes": op["nodes"]}, path)
        err = self._add_nodes(op["nodes"], anchor, path)
        if err:
            return err
        self._chain(anchor, op["nodes"], None, None)
        return []

    def remove(self, op: dict[str, Any], path: str) -> list[Issue]:
        nid = op["node"]
        node = self.node(nid)
        if node is None:
            return [Issue("G02", f"node '{nid}' không tồn tại", None, path)]
        if nid not in self.removable and nid not in self.added:
            return [Issue("G03", f"mẫu không cho phép bỏ node '{nid}' (removable_nodes: {sorted(self.removable)})", None, path)]
        owner = self.body_owner(nid)
        if owner is not None and owner["entry"] == nid:
            return [Issue("G03", f"không bỏ được '{nid}' vì là entry của '{owner['id']}'", None, path)]
        ins, outs = self.edges_to(nid), self.edges_from(nid)
        if len(ins) > 1 or len(outs) > 1:
            msg = f"chỉ bỏ được node có tối đa 1 cạnh vào và 1 cạnh ra ('{nid}' có {len(ins)} vào, {len(outs)} ra)"
            return [Issue("G03", msg, None, path)]
        bridge = None
        if ins and outs:
            bridge = {"from": self.g["edges"][ins[0]]["from"], "to": self.g["edges"][outs[0]]["to"]}
            if "when" in self.g["edges"][ins[0]]:
                bridge["when"] = self.g["edges"][ins[0]]["when"]
        self.g["edges"] = [e for i, e in enumerate(self.g["edges"]) if i not in set(ins) | set(outs)]
        if bridge is not None:
            self.g["edges"].append(bridge)
        self.g["nodes"] = [n for n in self.g["nodes"] if n["id"] != nid]
        if owner is not None:
            owner["body"].remove(nid)
        return []

    def set(self, op: dict[str, Any], path: str) -> list[Issue]:
        nid, fld = op["node"], op["field"]
        node = self.node(nid)
        if node is None:
            return [Issue("G02", f"node '{nid}' không tồn tại", None, path)]
        if fld not in self.editable.get(nid, set()):
            msg = f"mẫu không cho phép sửa '{nid}.{fld}' (editable_fields: {sorted(self.editable.get(nid, []))})"
            return [Issue("G03", msg, None, path)]
        node[fld] = copy.deepcopy(op["value"])
        return []


def apply_patches(doc: Any, registry: Registry | None = None) -> PatchResult:
    reg = registry or default_registry()
    issues = schema_issues(reg.validators["patch"], doc, "G01")
    if issues:
        return PatchResult(None, issues)
    base = doc["base"]
    template = reg.templates.get((base["template_id"], base["version"]))
    if template is None:
        return PatchResult(None, [Issue("G01", f"mẫu '{base['template_id']}' version {base['version']} không tồn tại", None, "/base")])

    graph = copy.deepcopy(template["graph"])
    graph["workflow_id"] = doc["workflow_id"]
    patcher = _Patcher(graph, template.get("customization", {}))
    for i, op in enumerate(doc["patches"]):
        issues += getattr(patcher, op["op"])(op, _json_path(["patches", i]))
    if issues:
        return PatchResult(None, issues)

    issues = [Issue(i.rule, i.message, i.node_id, "/resolved" + i.path) for i in validate_graph(graph, reg)]
    return PatchResult(graph, issues, graph_hash(graph))


def is_patch(doc: Any) -> bool:
    return isinstance(doc, dict) and "base" in doc and "patches" in doc
