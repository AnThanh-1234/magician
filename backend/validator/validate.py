"""Các luật của Static Validator cho Graph IR v1.6 (SAD 6.4 bước 5, DD-01).

| Luật | Nội dung |
| V01 | Hợp lệ JSON Schema |
| V02 | node_id và policy_slot duy nhất |
| V03 | Mọi node được tham chiếu đều tồn tại |
| V04 | Topology: một trigger, DAG, ranh giới body của foreach, mọi node đều tới được |
| V05 | Nhánh: condition true/false; switch phủ đủ enum, không nhánh chết; human_approval approved/rejected/timed_out |
| V06 | `ref` resolve được trong phạm vi hợp lệ, từ node chắc chắn đã chạy trước (dominator) |
| V07 | Kiểu dữ liệu khớp ở mức field (kể cả input của capability) |
| V08 | Capability / kiểu / post_process / model runtime tồn tại trong registry |
| V09 | Thao tác external phải qua human_approval purpose=content đứng trên mọi đường tới nó, và chỉ dùng bản đã duyệt |
| V10 | Node thực thi có timeout_ms, retry_policy, on_error |
| V11 | Không dùng thuộc tính nhạy cảm làm tiêu chí |
"""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import asdict, dataclass
from typing import Any

from jsonschema import Draft202012Validator

from .policy import find_sensitive_terms
from .registry import Registry, default_registry
from .schema_types import (
    NUMERIC,
    Resolved,
    TypeResolver,
    UnknownTypeError,
    compatible,
    literal_matches,
    named_type,
)

EXECUTOR_TYPES = ("trigger", "llm_task", "tool_call")
EXECUTOR_FIELDS = ("timeout_ms", "retry_policy", "on_error")
ORDERING_OPS = {"greater_than", "greater_than_or_equal", "less_than", "less_than_or_equal"}
APPROVAL_BRANCHES = {"approved", "rejected", "timed_out"}
CONTENT_OUTPUT_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["approved_artifact"],
    "properties": {"approved_artifact": {"$ref": "types/ArtifactRef.json"}},
}
DECISION_OUTPUT_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["comment"],
    "properties": {"comment": {"type": "string"}},
}
CORE_SCOPES = ("inputs", "vars", "trigger", "item", "nodes")


@dataclass(frozen=True)
class Issue:
    rule: str
    message: str
    node_id: str | None = None
    path: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def __str__(self) -> str:
        where = f" [{self.node_id}]" if self.node_id else ""
        return f"{self.rule}{where} {self.path}: {self.message}"


def _json_path(parts: Any) -> str:
    return "/" + "/".join(str(p) for p in parts)


def schema_issues(validator: Draft202012Validator, doc: Any, rule: str) -> list[Issue]:
    errors = sorted(validator.iter_errors(doc), key=lambda e: [str(p) for p in e.absolute_path])
    return [Issue(rule, e.message, None, _json_path(e.absolute_path)) for e in errors]


def operator_applies(op: str, lt: str, rt: str) -> bool:
    """Toán tử so sánh có áp dụng được cho hai kiểu khai báo không (dùng chung cho graph và policy)."""
    if op in ("equals", "not_equals"):
        return compatible(lt, rt) or compatible(rt, lt)
    if op in ORDERING_OPS:
        return lt in NUMERIC and rt in NUMERIC
    if op == "in":
        return rt == "array"
    return lt in ("array", "string")  # contains


# --------------------------------------------------------------------------- graph


class _Graph:
    """Graph đã qua V01: cung cấp tra cứu node, body, tổ tiên và dominator."""

    def __init__(self, raw: dict[str, Any]):
        self.raw = raw
        self.nodes: dict[str, dict[str, Any]] = {}
        self.index: dict[str, int] = {}
        for i, node in enumerate(raw["nodes"]):
            self.nodes.setdefault(node["id"], node)
            self.index.setdefault(node["id"], i)
        self.edges: list[dict[str, Any]] = raw["edges"]
        self.foreach_nodes = [n for n in raw["nodes"] if n["type"] == "foreach"]
        self.body_of: dict[str, str] = {}
        for f in self.foreach_nodes:
            for member in f["body"]:
                self.body_of.setdefault(member, f["id"])
        # Cạnh ngầm: foreach → entry của body
        self.succ: dict[str, list[str]] = defaultdict(list)
        for e in self.edges:
            self.succ[e["from"]].append(e["to"])
        for f in self.foreach_nodes:
            self.succ[f["id"]].append(f["entry"])
        self.pred: dict[str, set[str]] = defaultdict(set)
        for a, targets in list(self.succ.items()):
            for b in targets:
                self.pred[b].add(a)
        self.outgoing: dict[str, list[tuple[int, dict[str, Any]]]] = defaultdict(list)
        for i, e in enumerate(self.edges):
            self.outgoing[e["from"]].append((i, e))
        self._ancestors: dict[str, set[str]] = {}
        self._dominators: dict[str, set[str]] | None = None

    def ancestors(self, node_id: str) -> set[str]:
        if node_id not in self._ancestors:
            seen: set[str] = set()
            queue = deque(self.pred[node_id])
            while queue:
                x = queue.popleft()
                if x not in seen:
                    seen.add(x)
                    queue.extend(self.pred[x])
            self._ancestors[node_id] = seen
        return self._ancestors[node_id]

    def dominators(self, node_id: str) -> set[str]:
        """Các node nằm trên MỌI đường từ trigger tới node_id (không gồm chính nó).

        Chỉ gọi sau V04 (DAG, mọi node tới được từ trigger), nên duyệt theo thứ tự topo một lượt là đủ.
        """
        if self._dominators is None:
            indegree = {nid: len(self.pred[nid]) for nid in self.nodes}
            queue = deque(nid for nid, d in indegree.items() if d == 0)
            dom: dict[str, set[str]] = {}
            while queue:
                nid = queue.popleft()
                preds = [dom[p] | {p} for p in self.pred[nid]]
                dom[nid] = set.intersection(*preds) if preds else set()
                for nxt in self.succ[nid]:
                    indegree[nxt] -= 1
                    if indegree[nxt] == 0:
                        queue.append(nxt)
            self._dominators = dom
        return self._dominators.get(node_id, set())

    def path(self, node_id: str, *rest: Any) -> str:
        return _json_path(["nodes", self.index[node_id], *rest])

    def triggers(self) -> list[dict[str, Any]]:
        return [n for n in self.raw["nodes"] if n["type"] == "trigger"]


def validate_graph(graph: Any, registry: Registry | None = None) -> list[Issue]:
    """Trả về danh sách lỗi; rỗng nghĩa là graph hợp lệ.

    Lỗi cấu trúc (V01–V04) làm dừng sớm, vì các luật ngữ nghĩa phía sau cần cấu trúc đúng.
    """
    reg = registry or default_registry()

    issues = _check_schema(graph, reg)
    if issues:
        return issues

    g = _Graph(graph)
    issues = _v02_unique_ids(g) + _v03_references(g)
    if issues:
        return issues
    issues = _v04_topology(g)
    if issues:
        return issues

    issues += _v05_branches(g)
    issues += _v08_registry(g, reg)
    issues += _RefChecker(g, reg).run()  # V06, V07, V11 trên ref; V05 cho switch
    issues += _v09_approval(g, reg)
    issues += _v10_executor_fields(g)
    issues += _v11_inputs(g, reg)
    return issues


def _check_schema(graph: Any, reg: Registry) -> list[Issue]:
    errors = sorted(reg.graph_validator.iter_errors(graph), key=lambda e: [str(p) for p in e.absolute_path])
    issues = []
    for e in errors:
        parts = list(e.absolute_path)
        node_id = None
        if len(parts) >= 2 and parts[0] == "nodes" and isinstance(graph, dict):
            try:
                node_id = graph["nodes"][parts[1]].get("id")
            except (IndexError, KeyError, TypeError, AttributeError):
                node_id = None
        issues.append(Issue("V01", e.message, node_id, _json_path(parts)))
    return issues


def _v02_unique_ids(g: _Graph) -> list[Issue]:
    seen: set[str] = set()
    slots: dict[str, str] = {}
    rule_slots: dict[str, str] = {}
    issues = []
    for i, node in enumerate(g.raw["nodes"]):
        if node["id"] in seen:
            issues.append(Issue("V02", f"node_id '{node['id']}' bị trùng", node["id"], _json_path(["nodes", i, "id"])))
        seen.add(node["id"])
        slot = node.get("policy_slot")
        if slot is not None:
            if slot in slots:
                msg = f"policy_slot '{slot}' đã dùng ở node '{slots[slot]}'"
                issues.append(Issue("V02", msg, node["id"], _json_path(["nodes", i, "policy_slot"])))
            slots.setdefault(slot, node["id"])
        rslot = node.get("rule_slot")
        if rslot is not None:
            if rslot in rule_slots:
                msg = f"rule_slot '{rslot}' đã dùng ở node '{rule_slots[rslot]}'"
                issues.append(Issue("V02", msg, node["id"], _json_path(["nodes", i, "rule_slot"])))
            rule_slots.setdefault(rslot, node["id"])
    return issues


def _v03_references(g: _Graph) -> list[Issue]:
    issues = []

    def missing(target: str, node_id: str | None, path: str, what: str) -> None:
        if target not in g.nodes:
            issues.append(Issue("V03", f"{what} trỏ tới node không tồn tại '{target}'", node_id, path))

    for i, e in enumerate(g.edges):
        missing(e["from"], None, _json_path(["edges", i, "from"]), "edge")
        missing(e["to"], None, _json_path(["edges", i, "to"]), "edge")
    for node in g.raw["nodes"]:
        nid = node["id"]
        if node["type"] == "foreach":
            missing(node["entry"], nid, g.path(nid, "entry"), "entry")
            for j, member in enumerate(node["body"]):
                missing(member, nid, g.path(nid, "body", j), "body")
            if node["entry"] not in node["body"]:
                issues.append(Issue("V03", "entry phải nằm trong body", nid, g.path(nid, "entry")))
        if node["type"] == "tool_call" and "requires_approval" in node:
            missing(node["requires_approval"], nid, g.path(nid, "requires_approval"), "requires_approval")
        if node["type"] == "tool_call" and "notify_undo_node" in node:
            missing(node["notify_undo_node"], nid, g.path(nid, "notify_undo_node"), "notify_undo_node")
        on_error = node.get("on_error", "")
        if on_error.startswith("goto:"):
            missing(on_error[len("goto:") :], nid, g.path(nid, "on_error"), "on_error")
    return issues


def _v04_topology(g: _Graph) -> list[Issue]:
    issues = []
    triggers = g.triggers()
    if len(triggers) != 1:
        issues.append(Issue("V04", f"workflow phải có đúng 1 trigger (đang có {len(triggers)})", None, "/nodes"))
        return issues
    trigger_id = triggers[0]["id"]

    for i, e in enumerate(g.edges):
        if e["to"] == trigger_id:
            issues.append(Issue("V04", "trigger không được có cạnh đi vào", trigger_id, _json_path(["edges", i])))

    # Ranh giới body
    membership: dict[str, list[str]] = defaultdict(list)
    for f in g.foreach_nodes:
        for member in f["body"]:
            membership[member].append(f["id"])
    for member, owners in membership.items():
        if len(owners) > 1:
            issues.append(Issue("V04", f"node thuộc nhiều body: {owners}", member, g.path(member)))
        node = g.nodes[member]
        if node["type"] == "foreach":
            issues.append(Issue("V04", "chưa hỗ trợ foreach lồng nhau", member, g.path(member)))
        if node["type"] == "trigger":
            issues.append(Issue("V04", "trigger không được nằm trong body", member, g.path(member)))
    for f in g.foreach_nodes:
        if f["id"] in f["body"]:
            issues.append(Issue("V04", "foreach không được nằm trong body của chính nó", f["id"], g.path(f["id"], "body")))

    for i, e in enumerate(g.edges):
        a, b = e["from"], e["to"]
        body_a, body_b = g.body_of.get(a), g.body_of.get(b)
        if body_a != body_b:
            if body_b is not None and a == body_b:
                msg = f"foreach '{a}' vào body qua 'entry', không dùng edge trực tiếp tới '{b}'"
            elif body_b is not None:
                msg = f"edge từ ngoài vào body của '{body_b}' (chỉ được vào qua entry)"
            else:
                msg = f"edge từ body của '{body_a}' ra ngoài body"
            issues.append(Issue("V04", msg, a, _json_path(["edges", i])))

    # Chu trình (DFS lặp)
    WHITE, GREY, BLACK = 0, 1, 2
    color = {nid: WHITE for nid in g.nodes}
    for start in g.nodes:
        if color[start] != WHITE:
            continue
        stack = [(start, iter(g.succ[start]))]
        color[start] = GREY
        while stack:
            nid, it = stack[-1]
            nxt = next(it, None)
            if nxt is None:
                color[nid] = BLACK
                stack.pop()
            elif color.get(nxt) == GREY:
                issues.append(Issue("V04", f"chu trình qua cạnh '{nid}' → '{nxt}'", nid, g.path(nid)))
                color[nxt] = BLACK  # báo mỗi chu trình một lần
            elif color.get(nxt) == WHITE:
                color[nxt] = GREY
                stack.append((nxt, iter(g.succ[nxt])))

    # Mọi node phải tới được từ trigger
    reachable = {trigger_id}
    queue = deque([trigger_id])
    while queue:
        x = queue.popleft()
        for y in g.succ[x]:
            if y not in reachable:
                reachable.add(y)
                queue.append(y)
    for nid in g.nodes:
        if nid not in reachable:
            issues.append(Issue("V04", "node không thể tới được từ trigger", nid, g.path(nid)))
    return issues


def _v05_branches(g: _Graph) -> list[Issue]:
    """Hình dạng nhánh. Phủ đủ giá trị của switch cần biết kiểu nên được kiểm tra trong _RefChecker."""
    issues = []
    for nid, node in g.nodes.items():
        out = g.outgoing[nid]
        whens = [e.get("when") for _, e in out]
        t = node["type"]
        if t == "condition":
            if sorted(w or "" for w in whens) != ["false", "true"]:
                issues.append(
                    Issue("V05", f"condition phải có đúng 2 nhánh when=true và when=false (đang có {whens})", nid, g.path(nid))
                )
        elif t == "switch":
            if not out:
                issues.append(Issue("V05", "switch phải có ít nhất một nhánh", nid, g.path(nid)))
            seen: set[str] = set()
            for i, e in out:
                w = e.get("when")
                if w is None or (w != "default" and not w.startswith("case:")):
                    msg = f"nhánh ra từ switch phải có when='case:<giá trị>' hoặc 'default' (đang là {w!r})"
                    issues.append(Issue("V05", msg, nid, _json_path(["edges", i])))
                elif w in seen:
                    issues.append(Issue("V05", f"switch có hai nhánh cùng when='{w}'", nid, _json_path(["edges", i])))
                if w is not None:
                    seen.add(w)
        elif t == "human_approval":
            if "approved" not in whens:
                issues.append(Issue("V05", "human_approval phải có nhánh when=approved", nid, g.path(nid)))
            seen = set()
            for i, e in out:
                w = e.get("when")
                if w not in APPROVAL_BRANCHES:
                    msg = f"nhánh ra từ human_approval chỉ được là {sorted(APPROVAL_BRANCHES)} (đang là {w!r})"
                    issues.append(Issue("V05", msg, nid, _json_path(["edges", i])))
                elif w in seen:
                    issues.append(Issue("V05", f"human_approval có hai nhánh cùng when='{w}'", nid, _json_path(["edges", i])))
                seen.add(w)
        else:
            for i, e in out:
                if "when" in e:
                    issues.append(Issue("V05", f"node loại '{t}' không được có 'when' trên edge", nid, _json_path(["edges", i])))
    return issues


def _v08_registry(g: _Graph, reg: Registry) -> list[Issue]:
    issues = []
    for nid, node in g.nodes.items():
        t = node["type"]
        if t == "tool_call":
            cap = reg.capabilities.get(node["capability"])
            if cap is None:
                issues.append(Issue("V08", f"capability '{node['capability']}' không có trong registry", nid, g.path(nid, "capability")))
            elif cap.version != node["capability_version"]:
                msg = f"'{cap.name}' có version {cap.version}, graph yêu cầu {node['capability_version']}"
                issues.append(Issue("V08", msg, nid, g.path(nid, "capability_version")))
        elif t == "llm_task":
            if node["output_schema"] not in reg.types:
                issues.append(Issue("V08", f"kiểu '{node['output_schema']}' không có trong registry", nid, g.path(nid, "output_schema")))
            if "post_process" in node and node["post_process"] not in reg.post_process:
                issues.append(Issue("V08", f"post_process '{node['post_process']}' chưa được đăng ký", nid, g.path(nid, "post_process")))
            model_id = node["model_policy"]["model_id"]
            if model_id not in reg.runtime_models:
                msg = f"model '{model_id}' không nằm trong danh sách model runtime đã chốt (ADR-008)"
                issues.append(Issue("V08", msg, nid, g.path(nid, "model_policy", "model_id")))
        elif t == "human_approval" and node["purpose"] == "content":
            if node["approval_scope"] not in reg.capabilities:
                msg = f"approval_scope '{node['approval_scope']}' không phải capability đã đăng ký"
                issues.append(Issue("V08", msg, nid, g.path(nid, "approval_scope")))
    return issues


class _RefChecker:
    """Kiểm tra mọi `ref` trong graph: V06 (phạm vi/tồn tại), V07 (kiểu), V11 (nhạy cảm); V05 cho switch."""

    def __init__(self, g: _Graph, reg: Registry):
        self.g = g
        self.reg = reg
        self.types = TypeResolver(reg.types)
        self.issues: list[Issue] = []
        self._silent = 0

    # ---- tiện ích
    def _add(self, rule: str, message: str, node_id: str, path: str) -> None:
        if not self._silent:
            self.issues.append(Issue(rule, message, node_id, path))

    def run(self) -> list[Issue]:
        for node in self.g.nodes.values():
            t = node["type"]
            if t == "foreach":
                self.ref_operand(node["items"], node, ["items"])
            elif t == "llm_task":
                for key, value in node["input_mapping"].items():
                    self.mapping_value(value, node, ["input_mapping", key])
            elif t == "condition":
                self.expression(node["expression"], node, ["expression"])
            elif t == "switch":
                self.switch(node)
            elif t == "human_approval":
                source = "artifact_source" if node["purpose"] == "content" else "subject"
                self.ref_operand(node[source], node, [source])
                for key, value in node.get("render_context", {}).items():
                    self.mapping_value(value, node, ["render_context", key])
            elif t == "tool_call":
                self.tool_inputs(node)
        return self.issues

    # ---- phân giải ref
    def resolve(self, ref: str, node: dict[str, Any], path: str) -> Resolved | None:
        nid = node["id"]
        parts = ref.split(".")
        if any(p == "" for p in parts):
            self._add("V06", f"ref '{ref}' sai định dạng", nid, path)
            return None
        scope, rest = parts[0], parts[1:]
        try:
            if scope == "inputs":
                root = self.g.raw["inputs_schema"]
            elif scope == "vars":
                variables = self.g.raw.get("variables", {})
                if not rest or rest[0] not in variables:
                    self._add("V06", f"biến '{'.'.join(rest)}' không được khai báo trong variables", nid, path)
                    return None
                root, rest = {"type": variables[rest[0]]["type"]}, rest[1:]
            elif scope == "trigger":
                root = self.g.triggers()[0]["trigger_schema"]
            elif scope == "item":
                owner = self.g.body_of.get(nid)
                if owner is None:
                    self._add("V06", "phạm vi 'item' chỉ dùng được trong body của foreach", nid, path)
                    return None
                foreach = self.g.nodes[owner]
                if not rest or rest[0] != foreach["item_var"]:
                    self._add("V06", f"phải dùng 'item.{foreach['item_var']}' (item_var của '{owner}')", nid, path)
                    return None
                item_schema = self.item_schema(foreach)
                if item_schema is None:
                    return None
                root, rest = item_schema, rest[1:]
            elif scope == "nodes":
                root, rest = self._node_output(ref, rest, nid, path)
                if root is None:
                    return None
            elif scope in self.reg.context_scopes:
                root = {"$ref": f"types/{self.reg.context_scopes[scope]}.json"}
            else:
                allowed = ", ".join([*CORE_SCOPES, *sorted(self.reg.context_scopes)])
                self._add("V06", f"phạm vi '{scope}' không hợp lệ ({allowed})", nid, path)
                return None
            resolved = self.types.at_path(root, rest)
        except UnknownTypeError as exc:
            self._add("V08", f"kiểu '{exc}' không có trong registry", nid, path)
            return None
        if resolved is None:
            self._add("V06", f"không tìm thấy trường '{'.'.join(rest)}' trong '{ref}'", nid, path)
        return resolved

    def _node_output(self, ref: str, rest: list[str], nid: str, path: str) -> tuple[dict[str, Any] | None, list[str]]:
        if len(rest) < 2 or rest[1] != "output":
            self._add("V06", f"ref '{ref}' phải có dạng nodes.<node_id>.output[.field]", nid, path)
            return None, rest
        source = rest[0]
        if source not in self.g.nodes:
            self._add("V06", f"node '{source}' không tồn tại", nid, path)
            return None, rest
        if source not in self.g.dominators(nid):
            if source in self.g.ancestors(nid):
                msg = (
                    f"node '{source}' chỉ chạy trên một số nhánh tới '{nid}', nên có thể chưa có output "
                    "(chỉ ref tới node nằm trên mọi đường)"
                )
            else:
                msg = f"node '{source}' không chạy trước '{nid}', nên chưa có output"
            self._add("V06", msg, nid, path)
            return None, rest
        source_body = self.g.body_of.get(source)
        if source_body is not None and self.g.body_of.get(nid) != source_body:
            self._add("V06", f"output của '{source}' là theo từng item, không dùng được ngoài body của '{source_body}'", nid, path)
            return None, rest
        root = self.output_schema(self.g.nodes[source])
        if root is None:
            self._add("V06", f"node '{source}' không có output", nid, path)
            return None, rest
        return root, rest[2:]

    def item_schema(self, foreach: dict[str, Any]) -> dict[str, Any] | None:
        self._silent += 1  # lỗi của 'items' đã được báo tại chính node foreach
        try:
            resolved = self.resolve(foreach["items"]["ref"], foreach, "")
        finally:
            self._silent -= 1
        if resolved is None or resolved.json_type != "array" or "items" not in resolved.schema:
            return None
        return resolved.schema["items"]

    def output_schema(self, node: dict[str, Any]) -> dict[str, Any] | None:
        t = node["type"]
        if t == "llm_task":
            name = node["output_schema"]
            return {"$ref": f"types/{name}.json"} if name in self.reg.types else None
        if t == "human_approval":
            return CONTENT_OUTPUT_SCHEMA if node["purpose"] == "content" else DECISION_OUTPUT_SCHEMA
        if t == "tool_call":
            cap = self.reg.capabilities.get(node["capability"])
            return cap.output_schema if cap else None
        if t == "trigger":
            return node["trigger_schema"]
        return None

    # ---- toán hạng
    def ref_operand(self, op: dict[str, Any], node: dict[str, Any], rel: list[Any]) -> Resolved | None:
        nid = node["id"]
        path = self.g.path(nid, *rel)
        terms = find_sensitive_terms(op["ref"], self.reg.sensitive_terms)
        if terms:
            self._add("V11", f"ref '{op['ref']}' dùng thuộc tính nhạy cảm {terms}", nid, path)
        resolved = self.resolve(op["ref"], node, path)
        if resolved is None:
            return None
        if not compatible(resolved.json_type, op["type"]):
            self._add("V07", f"'{op['ref']}' có kiểu {resolved.describe()}, nhưng khai báo là {op['type']}", nid, path)
        return resolved

    def mapping_value(self, value: dict[str, Any], node: dict[str, Any], rel: list[Any]) -> Resolved | None:
        if "ref" in value:
            return self.ref_operand(value, node, rel)
        if not literal_matches(value["value"], value["type"]):
            self._add("V07", f"giá trị {value['value']!r} không phải kiểu {value['type']}", node["id"], self.g.path(node["id"], *rel))
            return None
        return Resolved({"type": value["type"]}, None)

    def expression(self, expr: dict[str, Any], node: dict[str, Any], rel: list[Any]) -> None:
        op = expr["operator"]
        if op in ("and", "or"):
            for i, arg in enumerate(expr["args"]):
                self.expression(arg, node, [*rel, "args", i])
            return
        if op == "not":
            self.expression(expr["arg"], node, [*rel, "arg"])
            return
        if op in ("is_null", "exists"):
            self.ref_operand(expr["arg"], node, [*rel, "arg"])
            return
        left = self.mapping_value(expr["left"], node, [*rel, "left"])
        right = self.mapping_value(expr["right"], node, [*rel, "right"])
        if left is None or right is None:
            return
        lt, rt = expr["left"]["type"], expr["right"]["type"]
        if not operator_applies(op, lt, rt):
            self._add("V07", f"toán tử '{op}' không áp dụng được cho {lt} và {rt}", node["id"], self.g.path(node["id"], *rel))

    def switch(self, node: dict[str, Any]) -> None:
        """V05 cho switch: giá trị rẽ nhánh phải là enum; mọi giá trị có nhánh (hoặc default); không có nhánh chết."""
        nid = node["id"]
        resolved = self.ref_operand(node["on"], node, ["on"])
        if resolved is None:
            return
        values = resolved.schema.get("enum")
        if not isinstance(values, list):
            msg = f"switch cần giá trị kiểu enum để kiểm tra đủ nhánh, '{node['on']['ref']}' không có enum"
            self._add("V05", msg, nid, self.g.path(nid, "on"))
            return
        whens = [e.get("when") or "" for _, e in self.g.outgoing[nid]]
        cases = {w[len("case:") :] for w in whens if w.startswith("case:")}
        for value in sorted(cases - {str(v) for v in values}):
            self._add("V05", f"nhánh case:{value} không bao giờ xảy ra (giá trị không có trong enum {values})", nid, self.g.path(nid))
        missing = [v for v in values if str(v) not in cases]
        if missing and "default" not in whens:
            self._add("V05", f"switch thiếu nhánh cho {missing} và không có nhánh default", nid, self.g.path(nid))

    def tool_inputs(self, node: dict[str, Any]) -> None:
        nid = node["id"]
        mapping = node["input_mapping"]
        cap = self.reg.capabilities.get(node["capability"])
        if cap is None:  # V08 đã báo; vẫn kiểm tra ref
            for key, value in mapping.items():
                self.mapping_value(value, node, ["input_mapping", key])
            return
        try:
            input_schema = self.types.deref(cap.input_schema).schema
        except UnknownTypeError as exc:
            self._add("V08", f"kiểu '{exc}' trong input của '{cap.name}' không tồn tại", nid, self.g.path(nid))
            return
        props = input_schema.get("properties", {})
        for key, value in mapping.items():
            rel = ["input_mapping", key]
            path = self.g.path(nid, *rel)
            if key not in props:
                self._add("V07", f"capability '{cap.name}' không có input '{key}'", nid, path)
                self.mapping_value(value, node, rel)
                continue
            expected = props[key]
            expected_name = named_type(expected)
            expected_resolved = self.types.deref(expected)
            source = self.mapping_value(value, node, rel)
            if source is None:
                continue
            if expected_name and source.type_name != expected_name:
                self._add("V07", f"input '{key}' cần kiểu {expected_name}, nhưng nhận {source.describe()}", nid, path)
            elif not expected_name and expected_resolved.json_type and not compatible(source.json_type, expected_resolved.json_type):
                self._add("V07", f"input '{key}' cần kiểu {expected_resolved.json_type}, nhưng nhận {source.describe()}", nid, path)
            if "value" in value:
                errors = list(Draft202012Validator(expected_resolved.schema).iter_errors(value["value"]))
                if errors:
                    self._add("V07", f"giá trị cho input '{key}' không hợp lệ: {errors[0].message}", nid, path)
        for key in input_schema.get("required", []):
            if key not in mapping:
                self._add("V07", f"thiếu input bắt buộc '{key}' của '{cap.name}'", nid, self.g.path(nid, "input_mapping"))


def _v09_approval(g: _Graph, reg: Registry) -> list[Issue]:
    issues = []
    profile = g.raw.get("execution_profile", "enterprise")
    for nid, node in g.nodes.items():
        if node["type"] != "tool_call":
            continue
        cap = reg.capabilities.get(node["capability"])
        if cap is None:
            continue
        approval_id = node.get("requires_approval")
        notify_id = node.get("notify_undo_node")
        if profile == "enterprise" and notify_id is not None:
            msg = "notify_undo_node chỉ dùng cho execution_profile='lite'; gói enterprise phải dùng requires_approval"
            issues.append(Issue("V09", msg, nid, g.path(nid, "notify_undo_node")))
        if cap.side_effect == "external" and not approval_id:
            if profile == "lite" and cap.lite_auto_allowed:
                if cap.undo_capability:
                    if not notify_id:
                        msg = (
                            f"ở gói lite, thao tác tự động có hoàn tác '{cap.name}' bắt buộc khai báo "
                            "notify_undo_node để báo chủ kèm nút Undo"
                        )
                        issues.append(Issue("V09", msg, nid, g.path(nid)))
                    else:
                        notify_node = g.nodes[notify_id]
                        if notify_node["type"] != "tool_call" or notify_node["capability"] != "chat.notify_owner":
                            msg = f"notify_undo_node '{notify_id}' phải gọi capability 'chat.notify_owner'"
                            issues.append(Issue("V09", msg, nid, g.path(nid, "notify_undo_node")))
                        elif nid not in g.dominators(notify_id):
                            msg = f"node '{nid}' phải chạy trước trên đường dẫn tới notify_undo_node '{notify_id}'"
                            issues.append(Issue("V09", msg, nid, g.path(nid, "notify_undo_node")))
                continue
            issues.append(Issue("V09", f"'{cap.name}' là thao tác external, bắt buộc có requires_approval", nid, g.path(nid)))
            continue
        if not approval_id:
            continue
        path = g.path(nid, "requires_approval")
        approval = g.nodes[approval_id]
        if approval["type"] != "human_approval":
            msg = f"requires_approval phải trỏ tới node human_approval, '{approval_id}' là {approval['type']}"
            issues.append(Issue("V09", msg, nid, path))
            continue
        if approval["purpose"] != "content":
            msg = f"'{approval_id}' là duyệt quyết định (decision); thao tác '{cap.name}' cần duyệt nội dung (purpose=content)"
            issues.append(Issue("V09", msg, nid, path))
            continue
        if approval_id not in g.dominators(nid):
            issues.append(Issue("V09", f"human_approval '{approval_id}' phải đứng trên mọi đường tới '{nid}'", nid, path))
        if approval["approval_scope"] != cap.name:
            msg = f"approval_scope '{approval['approval_scope']}' không khớp capability '{cap.name}'"
            issues.append(Issue("V09", msg, nid, path))
        if cap.side_effect == "external":
            prefix = f"nodes.{approval_id}.output"
            for key, value in node["input_mapping"].items():
                ref = value.get("ref")
                if ref is not None and ref != prefix and not ref.startswith(prefix + "."):
                    issues.append(
                        Issue(
                            "V09",
                            f"input '{key}' của thao tác external phải lấy từ bản đã duyệt "
                            f"({prefix}.approved_artifact), không được lấy từ '{ref}'",
                            nid,
                            g.path(nid, "input_mapping", key),
                        )
                    )
    return issues


def _v10_executor_fields(g: _Graph) -> list[Issue]:
    issues = []
    for nid, node in g.nodes.items():
        if node["type"] in EXECUTOR_TYPES:
            missing = [f for f in EXECUTOR_FIELDS if f not in node]
            if missing:
                issues.append(Issue("V10", f"node thực thi thiếu {missing}", nid, g.path(nid)))
    return issues


def _v11_inputs(g: _Graph, reg: Registry) -> list[Issue]:
    issues = []
    for name in g.raw["inputs_schema"].get("properties", {}):
        terms = find_sensitive_terms(name, reg.sensitive_terms)
        if terms:
            path = _json_path(["inputs_schema", "properties", name])
            issues.append(Issue("V11", f"input '{name}' là thuộc tính nhạy cảm {terms}", None, path))
    for name in g.raw.get("variables", {}):
        terms = find_sensitive_terms(name, reg.sensitive_terms)
        if terms:
            issues.append(Issue("V11", f"biến '{name}' là thuộc tính nhạy cảm {terms}", None, _json_path(["variables", name])))
    return issues
