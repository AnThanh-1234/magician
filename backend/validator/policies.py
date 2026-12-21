"""Kiểm tra Scoring Policy, Tier Preset, Approval Policy và Approval Preset (DD-01 mục 6.7, 8.7).

| Luật | Nội dung |
| S01 | Scoring Policy / Tier Preset hợp lệ JSON Schema |
| S02 | Thang 2–5 mức liên tục từ 0; mỗi tiêu chí có anchor cho đủ mọi mức |
| S03 | Tổng weight nhóm = 100; trong mỗi nhóm tổng weight tiêu chí = 100; id không trùng; không nhóm rỗng |
| S04 | Tier: id không trùng, min_score giảm dần nghiêm ngặt, tier cuối = 0, route thuộc pack và không phải route hệ thống |
| S05 | Knockout và cấp bậc trỏ tới tiêu chí có thật, mức nằm trong thang; on_fail là tier có route hold/reject |
| S06 | Không dùng thuộc tính nhạy cảm trong tiêu chí, anchor, nhãn |
| A01 | Approval Policy / Preset hợp lệ JSON Schema; id bước không trùng |
| A02 | Policy content có ít nhất một bước luôn áp dụng (không có 'when') |
| A03 | Tham chiếu hợp lệ: relation được pack hỗ trợ; escalate không trỏ về chính người duyệt;
|     | editable chỉ ở content; preset trỏ tới policy có thật |
| A04 | 'when' chỉ dùng ref được pack cho phép, đúng kiểu, literal thuộc enum |
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from .policy import find_sensitive_terms
from .registry import Registry, default_registry
from .schema_types import TypeResolver, UnknownTypeError, compatible, literal_matches
from .validate import Issue, _json_path, operator_applies, schema_issues

DECISION_ROUTES_FOR_FAIL = {"hold", "reject"}


# --------------------------------------------------------------------------- scoring


def _tier_issues(tiers: list[dict[str, Any]], reg: Registry, base: list[Any]) -> list[Issue]:
    issues = []
    seen: set[str] = set()
    for i, t in enumerate(tiers):
        path = _json_path([*base, i])
        if t["id"] in seen:
            issues.append(Issue("S04", f"tier '{t['id']}' bị trùng", None, path))
        seen.add(t["id"])
        if t["route"] not in reg.routes:
            issues.append(Issue("S04", f"route '{t['route']}' không có trong pack (được phép: {sorted(reg.routes)})", None, path))
        elif t["route"] in reg.system_routes:
            issues.append(Issue("S04", f"route '{t['route']}' chỉ do hệ thống tạo ra, tier không được gắn vào", None, path))
        if i > 0 and t["min_score"] >= tiers[i - 1]["min_score"]:
            issues.append(Issue("S04", "min_score phải giảm dần nghiêm ngặt theo thứ tự tier", None, path))
    if tiers and tiers[-1]["min_score"] != 0:
        issues.append(Issue("S04", "tier cuối phải có min_score = 0 để phủ kín thang 0–100", None, _json_path([*base, len(tiers) - 1])))
    return issues


def _sensitive(text: str, reg: Registry, what: str, path: str) -> list[Issue]:
    terms = find_sensitive_terms(text, reg.sensitive_terms)
    return [Issue("S06", f"{what} dùng thuộc tính nhạy cảm {terms}", None, path)] if terms else []


def validate_scoring_policy(policy: Any, registry: Registry | None = None) -> list[Issue]:
    reg = registry or default_registry()
    issues = schema_issues(reg.validators["scoring_policy"], policy, "S01")
    if issues:
        return issues

    # S02: thang và anchor
    values = sorted(s["value"] for s in policy["scale"])
    if values != list(range(len(values))):
        issues.append(Issue("S02", f"giá trị thang phải liên tục từ 0 và không trùng (đang là {values})", None, "/scale"))
    max_level = len(values) - 1
    expected_anchors = {str(v) for v in range(len(values))}

    # S03: nhóm và trọng số
    group_ids = [g["id"] for g in policy["groups"]]
    for i, gid in enumerate(group_ids):
        if gid in group_ids[:i]:
            issues.append(Issue("S03", f"nhóm '{gid}' bị trùng", None, _json_path(["groups", i])))
    total = sum(g["weight"] for g in policy["groups"])
    if total != 100:
        issues.append(Issue("S03", f"tổng weight các nhóm phải bằng 100 (đang là {total})", None, "/groups"))

    criteria = {c["id"]: c for c in policy["criteria"]}
    per_group: dict[str, int] = {gid: 0 for gid in group_ids}
    seen: set[str] = set()
    for i, c in enumerate(policy["criteria"]):
        path = _json_path(["criteria", i])
        if c["id"] in seen:
            issues.append(Issue("S03", f"tiêu chí '{c['id']}' bị trùng", None, path))
        seen.add(c["id"])
        if c["group"] not in per_group:
            issues.append(Issue("S03", f"tiêu chí '{c['id']}' thuộc nhóm không tồn tại '{c['group']}'", None, path))
        else:
            per_group[c["group"]] += c["weight"]
        if set(c["anchors"]) != expected_anchors:
            msg = f"tiêu chí '{c['id']}' phải có anchor cho đúng các mức {sorted(expected_anchors)} (đang có {sorted(c['anchors'])})"
            issues.append(Issue("S02", msg, None, path + "/anchors"))
        issues += _sensitive(f"{c['id']} {c['description']}", reg, f"tiêu chí '{c['id']}'", path)
        for level, text in c["anchors"].items():
            issues += _sensitive(text, reg, f"anchor mức {level} của '{c['id']}'", f"{path}/anchors/{level}")
    for gid, weight in per_group.items():
        if weight == 0:
            issues.append(Issue("S03", f"nhóm '{gid}' không có tiêu chí nào", None, "/groups"))
        elif weight != 100:
            issues.append(Issue("S03", f"tổng weight tiêu chí trong nhóm '{gid}' phải bằng 100 (đang là {weight})", None, "/criteria"))

    # S04: tier
    issues += _tier_issues(policy["tiers"], reg, ["tiers"])
    tier_routes = {t["id"]: t["route"] for t in policy["tiers"]}

    # S05: knockout và cấp bậc
    for i, k in enumerate(policy.get("knockouts", [])):
        path = _json_path(["knockouts", i])
        if k["criterion"] not in criteria:
            issues.append(Issue("S05", f"knockout trỏ tới tiêu chí không tồn tại '{k['criterion']}'", None, path))
        if k["min_level"] > max_level:
            issues.append(Issue("S05", f"min_level {k['min_level']} vượt mức cao nhất của thang ({max_level})", None, path))
        route = tier_routes.get(k["on_fail"])
        if route is None:
            issues.append(Issue("S05", f"on_fail trỏ tới tier không tồn tại '{k['on_fail']}'", None, path))
        elif route not in DECISION_ROUTES_FOR_FAIL:
            issues.append(Issue("S05", f"on_fail phải là tier có route hold hoặc reject ('{k['on_fail']}' là {route})", None, path))
    level_ids: set[str] = set()
    for i, lvl in enumerate(policy.get("job_levels", [])):
        path = _json_path(["job_levels", i])
        if lvl["id"] in level_ids:
            issues.append(Issue("S05", f"cấp bậc '{lvl['id']}' bị trùng", None, path))
        level_ids.add(lvl["id"])
        for cid, level in lvl["requirements"].items():
            if cid not in criteria:
                issues.append(Issue("S05", f"cấp '{lvl['id']}' yêu cầu tiêu chí không tồn tại '{cid}'", None, f"{path}/requirements/{cid}"))
            if level > max_level:
                msg = f"cấp '{lvl['id']}' yêu cầu mức {level} vượt thang ({max_level})"
                issues.append(Issue("S05", msg, None, f"{path}/requirements/{cid}"))

    # S06: nhãn
    issues += _sensitive(policy["title"], reg, "tiêu đề", "/title")
    for i, t in enumerate(policy["tiers"]):
        issues += _sensitive(t["label"], reg, f"nhãn tier '{t['id']}'", _json_path(["tiers", i, "label"]))
    return issues


def validate_tier_preset(preset: Any, registry: Registry | None = None) -> list[Issue]:
    reg = registry or default_registry()
    issues = schema_issues(reg.validators["tier_preset"], preset, "S01")
    if issues:
        return issues
    issues = _tier_issues(preset["tiers"], reg, ["tiers"])
    for i, t in enumerate(preset["tiers"]):
        issues += _sensitive(t["label"], reg, f"nhãn tier '{t['id']}'", _json_path(["tiers", i, "label"]))
    return issues


# --------------------------------------------------------------------------- approval


def iter_assignees(policy: dict[str, Any]) -> Iterator[tuple[dict[str, Any], str]]:
    """Mọi chỗ khai báo người duyệt trong policy, kèm JSON path."""
    for i, step in enumerate(policy.get("steps", [])):
        base = ["steps", i]
        yield step["assignees"], _json_path([*base, "assignees"])
        if "fallback" in step:
            yield step["fallback"], _json_path([*base, "fallback"])
        to = step.get("on_timeout", {}).get("to")
        if to is not None:
            yield to, _json_path([*base, "on_timeout", "to"])


def iter_comparisons(expr: dict[str, Any], base: list[Any]) -> Iterator[tuple[dict[str, Any], list[Any]]]:
    op = expr["operator"]
    if op in ("and", "or"):
        for i, arg in enumerate(expr["args"]):
            yield from iter_comparisons(arg, [*base, "args", i])
    elif op == "not":
        yield from iter_comparisons(expr["arg"], [*base, "arg"])
    else:
        yield expr, base


def when_literals(policy: dict[str, Any], ref: str) -> Iterator[tuple[Any, str]]:
    """Các giá trị literal được so với `ref` trong mọi 'when' của policy (dùng cho J02)."""
    for i, step in enumerate(policy.get("steps", [])):
        if "when" not in step:
            continue
        for expr, path in iter_comparisons(step["when"], ["steps", i, "when"]):
            sides = [expr.get("left"), expr.get("right")]
            if any(isinstance(s, dict) and s.get("ref") == ref for s in sides):
                for s in sides:
                    if isinstance(s, dict) and "value" in s:
                        values = s["value"] if isinstance(s["value"], list) else [s["value"]]
                        for v in values:
                            yield v, _json_path(path)


class _WhenChecker:
    """A04: 'when' của approval policy chỉ dùng ref pack cho phép, đúng kiểu, literal thuộc enum."""

    def __init__(self, reg: Registry):
        self.reg = reg
        self.types = TypeResolver(reg.types)
        cfg = reg.approval_when
        self.allowed = set(cfg.get("refs", []))
        self.scopes: dict[str, str] = cfg.get("scopes", {})

    def resolve(self, ref: str) -> dict[str, Any] | None:
        for prefix, type_name in self.scopes.items():
            if ref.startswith(prefix + "."):
                try:
                    resolved = self.types.at_path({"$ref": f"types/{type_name}.json"}, ref[len(prefix) + 1 :].split("."))
                except UnknownTypeError:
                    return None
                return resolved.schema if resolved else None
        return None

    def check(self, expr: dict[str, Any], base: list[Any]) -> list[Issue]:
        issues = []
        for cmp_expr, path_parts in iter_comparisons(expr, base):
            path = _json_path(path_parts)
            operands = [cmp_expr["arg"]] if "arg" in cmp_expr else [cmp_expr["left"], cmp_expr["right"]]
            schemas: list[dict[str, Any] | None] = []
            for operand in operands:
                if "ref" not in operand:
                    if not literal_matches(operand["value"], operand["type"]):
                        issues.append(Issue("A04", f"giá trị {operand['value']!r} không phải kiểu {operand['type']}", None, path))
                    schemas.append(None)
                    continue
                ref = operand["ref"]
                if ref not in self.allowed:
                    issues.append(Issue("A04", f"'when' không được dùng ref '{ref}' (được phép: {sorted(self.allowed)})", None, path))
                    schemas.append(None)
                    continue
                schema = self.resolve(ref)
                if schema is None or not compatible(schema.get("type"), operand["type"]):
                    actual = schema.get("type") if schema else "không xác định"
                    issues.append(Issue("A04", f"'{ref}' có kiểu {actual}, nhưng khai báo là {operand['type']}", None, path))
                schemas.append(schema)
            if "arg" in cmp_expr:
                continue
            left, right = cmp_expr["left"], cmp_expr["right"]
            if not operator_applies(cmp_expr["operator"], left["type"], right["type"]):
                msg = f"toán tử '{cmp_expr['operator']}' không áp dụng được cho {left['type']} và {right['type']}"
                issues.append(Issue("A04", msg, None, path))
            # literal so với trường enum phải nằm trong enum
            for schema, other in ((schemas[0], right), (schemas[1], left)):
                if schema and "enum" in schema and "value" in other:
                    values = other["value"] if isinstance(other["value"], list) else [other["value"]]
                    bad = [v for v in values if v not in schema["enum"]]
                    if bad:
                        issues.append(Issue("A04", f"giá trị {bad} không thuộc {schema['enum']}", None, path))
        return issues


def validate_approval_policy(policy: Any, registry: Registry | None = None) -> list[Issue]:
    reg = registry or default_registry()
    issues = schema_issues(reg.validators["approval_policy"], policy, "A01")
    if issues:
        return issues

    steps = policy["steps"]
    seen: set[str] = set()
    for i, step in enumerate(steps):
        if step["id"] in seen:
            issues.append(Issue("A01", f"bước '{step['id']}' bị trùng", None, _json_path(["steps", i, "id"])))
        seen.add(step["id"])

    if policy["purpose"] == "content" and all("when" in s for s in steps):
        msg = (
            "policy duyệt nội dung phải có ít nhất một bước không có 'when' "
            "(bước duyệt trước thao tác external không được bỏ qua bằng điều kiện)"
        )
        issues.append(Issue("A02", msg, None, "/steps"))

    for assignee, path in iter_assignees(policy):
        rel = assignee.get("relation")
        if rel is not None and rel not in reg.relations:
            issues.append(Issue("A03", f"relation '{rel}' không được hỗ trợ (có: {sorted(reg.relations)})", None, path))
    when_checker = _WhenChecker(reg)
    for i, step in enumerate(steps):
        path = _json_path(["steps", i])
        timeout = step["on_timeout"]
        if timeout["action"] == "escalate" and timeout["to"] == step["assignees"]:
            issues.append(Issue("A03", "escalate phải chuyển cho người khác với người duyệt của bước", None, path + "/on_timeout/to"))
        if "editable" in step and policy["purpose"] != "content":
            issues.append(Issue("A03", "'editable' chỉ dùng cho policy duyệt nội dung", None, path + "/editable"))
        if "when" in step:
            issues += when_checker.check(step["when"], ["steps", i, "when"])
    return issues


def validate_approval_preset(preset: Any, registry: Registry | None = None) -> list[Issue]:
    reg = registry or default_registry()
    issues = schema_issues(reg.validators["approval_preset"], preset, "A01")
    if issues:
        return issues
    for slot, policy_id in preset["bindings"].items():
        if reg.latest_approval_policy(policy_id) is None:
            issues.append(Issue("A03", f"slot '{slot}' trỏ tới approval policy không tồn tại '{policy_id}'", None, f"/bindings/{slot}"))
    return issues
