"""Kiểm tra mẫu agent trong danh mục (SAD 5.6, DD-01).

| Luật | Nội dung |
| T01 | Hợp lệ agent_template.schema.json; pack tồn tại |
| T02 | Tham số: id duy nhất; target trỏ đúng vị trí trong graph; giá trị trong graph = default và hợp lệ theo schema;
|     | preset được liệt kê tồn tại, default nằm trong options; customization trỏ tới node / trường có thật |
| T03 | Nhất quán: biến tenant_config ↔ câu hỏi; capability cần kết nối ↔ tham số connector;
|     | preset duyệt phủ đúng mọi policy_slot của graph với purpose khớp |

Graph bên trong mẫu được kiểm tra bằng toàn bộ luật V01–V11.
"""

from __future__ import annotations

from typing import Any

from jsonschema import Draft202012Validator

from .registry import Registry, default_registry
from .validate import Issue, _json_path, schema_issues, validate_graph

_MISSING = object()
_LOCKED_FIELDS = {"id", "type"}


def _resolve_pointer(doc: Any, pointer: str) -> Any:
    current = doc
    for raw in pointer.split("/")[1:]:
        token = raw.replace("~1", "/").replace("~0", "~")
        if isinstance(current, dict) and token in current:
            current = current[token]
        elif isinstance(current, list) and token.isdigit() and int(token) < len(current):
            current = current[int(token)]
        else:
            return _MISSING
    return current


def _schema_errors(schema: dict[str, Any], value: Any) -> list[str]:
    return [e.message for e in Draft202012Validator(schema).iter_errors(value)]


def _check_graph_value(p: dict[str, Any], graph: dict[str, Any], nodes: dict[str, Any], path: str) -> list[Issue]:
    target = p["target"]
    if "node" in target:
        if target["node"] not in nodes:
            return [Issue("T02", f"target trỏ tới node không tồn tại '{target['node']}'", None, path)]
        base, where = nodes[target["node"]], f"node '{target['node']}'{target['pointer']}"
    else:
        base, where = graph, target["pointer"]
    current = _resolve_pointer(base, target["pointer"])
    if current is _MISSING:
        return [Issue("T02", f"target {where} không tồn tại trong graph", None, path)]
    issues = [Issue("T02", f"default của '{p['id']}' không hợp lệ: {msg}", None, path) for msg in _schema_errors(p["schema"], p["default"])]
    if current != p["default"]:
        issues.append(Issue("T02", f"giá trị tại {where} là {current!r}, khác default {p['default']!r}", None, path))
    return issues


def _check_preset(p: dict[str, Any], slots: dict[str, dict[str, Any]], reg: Registry, path: str) -> list[Issue]:
    issues = []
    if p["default"] not in p["options"]:
        issues.append(Issue("T02", f"default '{p['default']}' không nằm trong options", None, path))
    catalog = reg.approval_presets if p["preset_type"] == "approval" else reg.tier_presets
    for option in p["options"]:
        preset = catalog.get(option)
        if preset is None:
            issues.append(Issue("T02", f"preset '{option}' không có trong pack", None, path))
            continue
        if p["preset_type"] != "approval":
            continue
        bindings = preset["bindings"]
        for slot in sorted(set(slots) - set(bindings)):
            issues.append(Issue("T03", f"preset '{option}' không gắn policy cho slot '{slot}'", None, path))
        for slot in sorted(set(bindings) - set(slots)):
            issues.append(Issue("T03", f"preset '{option}' gắn policy cho slot '{slot}' không có trong graph", None, path))
        for slot in sorted(set(bindings) & set(slots)):
            policy = reg.latest_approval_policy(bindings[slot])
            purpose = slots[slot]["purpose"]
            if policy is not None and policy["purpose"] != purpose:
                msg = f"preset '{option}': slot '{slot}' cần policy purpose={purpose}, '{policy['policy_id']}' là {policy['purpose']}"
                issues.append(Issue("T03", msg, None, path))
    return issues


def _check_customization(custom: dict[str, Any], graph: dict[str, Any], nodes: dict[str, Any]) -> list[Issue]:
    issues = []
    entries = {n["entry"] for n in graph["nodes"] if n["type"] == "foreach"}
    for i, nid in enumerate(custom.get("removable_nodes", [])):
        path = _json_path(["customization", "removable_nodes", i])
        if nid not in nodes:
            issues.append(Issue("T02", f"removable_nodes trỏ tới node không tồn tại '{nid}'", None, path))
            continue
        ins = sum(1 for e in graph["edges"] if e["to"] == nid)
        outs = sum(1 for e in graph["edges"] if e["from"] == nid)
        if nodes[nid]["type"] == "trigger" or nid in entries or ins > 1 or outs > 1:
            issues.append(Issue("T02", f"'{nid}' không bỏ được (trigger, entry của foreach, hoặc có nhiều hơn 1 cạnh vào/ra)", None, path))
    for nid, fields in custom.get("editable_fields", {}).items():
        path = _json_path(["customization", "editable_fields", nid])
        if nid not in nodes:
            issues.append(Issue("T02", f"editable_fields trỏ tới node không tồn tại '{nid}'", None, path))
            continue
        for fld in fields:
            if fld in _LOCKED_FIELDS or fld not in nodes[nid]:
                issues.append(Issue("T02", f"trường '{fld}' của '{nid}' không tồn tại hoặc không được phép sửa", None, path))
    return issues


def validate_template(template: Any, registry: Registry | None = None) -> list[Issue]:
    reg = registry or default_registry()
    issues = schema_issues(reg.validators["template"], template, "T01")
    if issues:
        return issues
    if template["pack"] not in reg.packs:
        return [Issue("T01", f"pack '{template['pack']}' không tồn tại", None, "/pack")]

    graph = template["graph"]
    issues = [Issue(i.rule, i.message, i.node_id, "/graph" + i.path) for i in validate_graph(graph, reg)]
    if any(i.rule in ("V01", "V02", "V03", "V04") for i in issues):
        return issues  # graph hỏng cấu trúc: không kiểm tra tiếp tham số

    nodes = {n["id"]: n for n in graph["nodes"]}
    slots = {n["policy_slot"]: n for n in graph["nodes"] if n["type"] == "human_approval"}
    seen: set[str] = set()
    settings: set[str] = set()
    connector_caps: dict[str, str] = {}
    has_approval_preset = False

    for i, p in enumerate(template["parameters"]):
        path = _json_path(["parameters", i])
        if p["id"] in seen:
            issues.append(Issue("T02", f"tham số '{p['id']}' bị trùng", None, path))
        seen.add(p["id"])
        kind = p["kind"]
        if kind == "graph_value":
            issues += _check_graph_value(p, graph, nodes, path)
        elif kind == "tenant_setting":
            settings.add(p["setting"])
            if "default" in p:
                for msg in _schema_errors(p["schema"], p["default"]):
                    issues.append(Issue("T02", f"default của '{p['id']}' không hợp lệ: {msg}", None, path))
        elif kind == "policy_preset":
            has_approval_preset |= p["preset_type"] == "approval"
            issues += _check_preset(p, slots, reg, path)
        else:  # connector
            for cap_name in p["capabilities"]:
                cap = reg.capabilities.get(cap_name)
                if cap is None:
                    issues.append(Issue("T03", f"capability '{cap_name}' không có trong registry", None, path))
                elif cap.connector_provider != p["provider"]:
                    issues.append(Issue("T03", f"'{cap_name}' không dùng kết nối '{p['provider']}'", None, path))
                connector_caps[cap_name] = p["provider"]

    if slots and not has_approval_preset:
        msg = f"graph có điểm duyệt {sorted(slots)} nhưng mẫu không hỏi ai duyệt (thiếu policy_preset approval)"
        issues.append(Issue("T03", msg, None, "/parameters"))

    # Biến lấy từ cài đặt tenant phải có câu hỏi tương ứng, và ngược lại
    tenant_vars = {name for name, v in graph.get("variables", {}).items() if v["source"] == "tenant_config"}
    for name in sorted(tenant_vars - settings):
        issues.append(Issue("T03", f"biến vars.{name} lấy từ cài đặt tenant nhưng không có câu hỏi tenant_setting", None, "/parameters"))
    for name in sorted(settings - tenant_vars):
        issues.append(Issue("T03", f"tenant_setting '{name}' không được graph sử dụng", None, "/parameters"))

    # Capability cần kết nối phải có tham số connector, và ngược lại
    used = {n["capability"] for n in graph["nodes"] if n["type"] == "tool_call"}
    for cap_name in sorted(used):
        cap = reg.capabilities.get(cap_name)
        if cap and cap.connector_provider and cap_name not in connector_caps:
            issues.append(Issue("T03", f"'{cap_name}' cần kết nối '{cap.connector_provider}' nhưng mẫu không hỏi", None, "/parameters"))
    for cap_name in sorted(set(connector_caps) - used):
        issues.append(Issue("T03", f"tham số connector yêu cầu '{cap_name}' nhưng graph không dùng", None, "/parameters"))

    issues += _check_customization(template.get("customization", {}), graph, nodes)
    return issues


def is_template(doc: Any) -> bool:
    return isinstance(doc, dict) and "template_id" in doc and "graph" in doc
