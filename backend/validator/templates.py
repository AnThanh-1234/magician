"""Kiểm tra mẫu agent trong danh mục (SAD 5.6).

| Luật | Nội dung |
| T01 | Hợp lệ agent_template.schema.json; pack tồn tại |
| T02 | Tham số: id duy nhất; target trỏ đúng vị trí trong graph; giá trị trong graph = default và hợp lệ theo schema của tham số |
| T03 | Nhất quán: mọi biến tenant_config có câu hỏi; mọi capability cần kết nối đều có tham số connector và ngược lại |

Graph bên trong mẫu được kiểm tra bằng toàn bộ luật V01–V11.
"""

from __future__ import annotations

from typing import Any

from jsonschema import Draft202012Validator

from .registry import Registry, default_registry
from .validate import Issue, _json_path, validate_graph

_MISSING = object()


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


def validate_template(template: Any, registry: Registry | None = None) -> list[Issue]:
    reg = registry or default_registry()
    assert reg.template_validator is not None
    errors = list(reg.template_validator.iter_errors(template))
    if errors:
        return [Issue("T01", e.message, None, _json_path(e.absolute_path)) for e in errors]
    if template["pack"] not in reg.packs:
        return [Issue("T01", f"pack '{template['pack']}' không tồn tại", None, "/pack")]

    graph = template["graph"]
    issues = [
        Issue(i.rule, i.message, i.node_id, "/graph" + i.path) for i in validate_graph(graph, reg)
    ]
    if any(i.rule in ("V01", "V02", "V03", "V04") for i in issues):
        return issues  # graph hỏng cấu trúc: không kiểm tra tiếp tham số

    nodes = {n["id"]: n for n in graph["nodes"]}
    seen: set[str] = set()
    settings: set[str] = set()
    connector_caps: dict[str, str] = {}

    for i, p in enumerate(template["parameters"]):
        path = _json_path(["parameters", i])
        if p["id"] in seen:
            issues.append(Issue("T02", f"tham số '{p['id']}' bị trùng", None, path))
        seen.add(p["id"])
        kind = p["kind"]

        if kind in ("graph_value", "rubric"):
            target = p["target"]
            if "node" in target:
                if target["node"] not in nodes:
                    issues.append(Issue("T02", f"target trỏ tới node không tồn tại '{target['node']}'", None, path))
                    continue
                base, where = nodes[target["node"]], f"node '{target['node']}'{target['pointer']}"
            else:
                base, where = graph, target["pointer"]
            current = _resolve_pointer(base, target["pointer"])
            if current is _MISSING:
                issues.append(Issue("T02", f"target {where} không tồn tại trong graph", None, path))
                continue
            for msg in _schema_errors(p["schema"], p["default"]):
                issues.append(Issue("T02", f"default của '{p['id']}' không hợp lệ: {msg}", None, path))
            if current != p["default"]:
                issues.append(Issue("T02", f"giá trị tại {where} là {current!r}, khác default {p['default']!r}", None, path))
            if kind == "rubric":
                rubric_file = reg.contracts_dir / "domain_packs" / template["pack"] / "rubrics" / f"{p['default']}.json"
                if not rubric_file.is_file():
                    issues.append(Issue("T02", f"rubric mặc định '{p['default']}' không có trong pack", None, path))

        elif kind == "tenant_setting":
            settings.add(p["setting"])
            if "default" in p:
                for msg in _schema_errors(p["schema"], p["default"]):
                    issues.append(Issue("T02", f"default của '{p['id']}' không hợp lệ: {msg}", None, path))

        else:  # connector
            for cap_name in p["capabilities"]:
                cap = reg.capabilities.get(cap_name)
                if cap is None:
                    issues.append(Issue("T03", f"capability '{cap_name}' không có trong registry", None, path))
                elif cap.connector_provider != p["provider"]:
                    issues.append(Issue("T03", f"'{cap_name}' không dùng kết nối '{p['provider']}'", None, path))
                connector_caps[cap_name] = p["provider"]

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
    return issues


def is_template(doc: Any) -> bool:
    return isinstance(doc, dict) and "template_id" in doc and "graph" in doc
