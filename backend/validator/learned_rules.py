"""Kiểm tra Learned Rules (trí nhớ quy tắc ngoại lệ khi gặp tình huống đặc biệt lúc chạy — DD-02, L01–L04).

| Luật | Nội dung |
| L01 | Hợp lệ learned_rule.schema.json; pack tồn tại |
| L02 | Ràng buộc đồ thị & kiểu: workflow/rule_slot tồn tại, cùng execution_profile; biểu thức 'when' đúng phạm vi/kiểu tại
|     | chính node gắn rule_slot; không chứa thuộc tính nhạy cảm ở tiêu đề hoặc điều kiện |
| L03 | An toàn hành động: Learned Rule không được gắn vào hoặc bỏ qua điểm duyệt nội dung (purpose=content);
|     | override_route phải trỏ tới hướng rẽ nhánh hợp lệ của pack / node switch |
| L04 | Kiểm tra xung đột tập quy tắc: không trùng (rule_id, version); hai rule cùng slot không được có cùng điều kiện 'when'
|     | hoặc cùng priority nhưng hành động 'effect' khác nhau |
"""

from __future__ import annotations

from typing import Any

from .policy import find_sensitive_terms
from .registry import Registry, default_registry
from .runtime import canonical_json, schema_issues_with_format
from .validate import Issue, _Graph, _RefChecker, validate_graph

_ACTIVE_STATUSES = {"pending_user_confirmation", "active"}


def _expr_refs(expr: dict[str, Any]) -> list[str]:
    op = expr.get("operator")
    if op in ("and", "or"):
        return [r for arg in expr.get("args", []) for r in _expr_refs(arg)]
    if op == "not":
        return _expr_refs(expr["arg"])
    if op in ("is_null", "exists"):
        arg = expr.get("arg", {})
        return [arg["ref"]] if "ref" in arg else []
    refs = []
    for side in ("left", "right"):
        s = expr.get(side, {})
        if isinstance(s, dict) and "ref" in s:
            refs.append(s["ref"])
    return refs


def validate_learned_rule(
    rule: Any,
    registry: Registry | None = None,
    graph: dict[str, Any] | None = None,
) -> list[Issue]:
    reg = registry or default_registry()
    issues = schema_issues_with_format(reg.validators["learned_rule"], rule, "L01")
    if issues:
        return issues
    scope = rule["scope"]
    pack = scope["pack"]
    if pack not in reg.packs:
        issues.append(Issue("L01", f"pack '{pack}' không tồn tại", None, "/scope/pack"))
        return issues

    # L02: kiểm từ nhạy cảm ngay trên tiêu đề và các ref
    title_terms = find_sensitive_terms(rule["title"], reg.sensitive_terms)
    if title_terms:
        issues.append(Issue("L02", f"tiêu đề Learned Rule dùng thuộc tính nhạy cảm {title_terms}", None, "/title"))

    target_graph = graph
    if target_graph is None:
        found = reg.example_graphs.get(scope["workflow_id"])
        if found is not None:
            target_graph = found[1]

    target_node: dict[str, Any] | None = None
    g_obj: _Graph | None = None
    if target_graph is not None:
        graph_profile = target_graph.get("execution_profile", "enterprise")
        if rule["execution_profile"] != graph_profile:
            msg = f"rule có execution_profile='{rule['execution_profile']}' khác graph ('{graph_profile}')"
            issues.append(Issue("L02", msg, None, "/execution_profile"))
        if not any(i.rule in ("V01", "V02", "V03", "V04") for i in validate_graph(target_graph, reg)):
            g_obj = _Graph(target_graph)
            target_node = next((n for n in target_graph["nodes"] if n.get("rule_slot") == scope["rule_slot"]), None)
            if target_node is None:
                msg = f"rule_slot '{scope['rule_slot']}' không tồn tại trong workflow '{scope['workflow_id']}'"
                issues.append(Issue("L02", msg, None, "/scope/rule_slot"))
            else:
                checker = _RefChecker(g_obj, reg)
                checker.expression(rule["when"], target_node, ["when"])
                for gi in checker.issues:
                    issues.append(Issue("L02", gi.message, target_node["id"], "/when"))
    else:
        for ref in _expr_refs(rule["when"]):
            terms = find_sensitive_terms(ref, reg.sensitive_terms)
            if terms:
                issues.append(Issue("L02", f"ref '{ref}' dùng thuộc tính nhạy cảm {terms}", None, "/when"))

    # L03: bất biến an toàn của hiệu lực quy tắc
    if target_node is not None and target_node["type"] == "human_approval" and target_node.get("purpose") == "content":
        msg = "Learned Rule không được gắn vào hoặc bỏ qua điểm duyệt nội dung (human_approval purpose=content)"
        issues.append(Issue("L03", msg, target_node["id"], "/scope/rule_slot"))

    effect = rule["effect"]
    if effect["action"] == "override_route":
        target_route = effect["target_route"]
        allowed_routes = set(reg.pack_routes.get(pack, set()))
        if target_node is not None and g_obj is not None and target_node["type"] == "switch":
            switch_cases = {
                e["when"][len("case:") :]
                for _, e in g_obj.outgoing[target_node["id"]]
                if isinstance(e.get("when"), str) and e["when"].startswith("case:")
            }
            if switch_cases:
                allowed_routes = switch_cases
        if allowed_routes and target_route not in allowed_routes:
            msg = f"target_route '{target_route}' không thuộc các nhánh hợp lệ {sorted(allowed_routes)}"
            issues.append(Issue("L03", msg, None, "/effect/target_route"))

    return issues


def validate_learned_rule_set(
    rules: list[dict[str, Any]],
    registry: Registry | None = None,
    graph: dict[str, Any] | None = None,
) -> list[Issue]:
    """Kiểm tra một danh sách Learned Rules và phát hiện xung đột (L04) giữa các rule đang hiệu lực/chờ duyệt."""
    reg = registry or default_registry()
    issues: list[Issue] = []
    seen_versions: set[tuple[str, int]] = set()
    by_cond: dict[tuple[str, str, str, str], tuple[str, str]] = {}
    by_prio: dict[tuple[str, str, str, int], tuple[str, str]] = {}

    for idx, rule in enumerate(rules):
        prefix = f"/rules/{idx}"
        rule_issues = validate_learned_rule(rule, reg, graph=graph)
        issues.extend(Issue(i.rule, i.message, i.node_id, prefix + i.path) for i in rule_issues)
        if any(i.rule == "L01" for i in rule_issues):
            continue

        rv = (rule["rule_id"], rule["version"])
        if rv in seen_versions:
            issues.append(Issue("L04", f"trùng rule_id '{rv[0]}' version {rv[1]}", None, prefix))
        seen_versions.add(rv)

        if rule["status"] not in _ACTIVE_STATUSES:
            continue

        scope = rule["scope"]
        slot_key = (scope["workflow_id"], scope["rule_slot"], scope.get("job_id") or "*")
        cond_sig = canonical_json(rule["when"])
        effect_sig = canonical_json(rule["effect"])

        cond_key = (*slot_key, cond_sig)
        if cond_key in by_cond:
            prev_id, prev_eff = by_cond[cond_key]
            if prev_eff != effect_sig:
                msg = f"RULE_CONFLICT: '{rule['rule_id']}' có cùng điều kiện 'when' với '{prev_id}' nhưng hành động trái ngược"
                issues.append(Issue("L04", msg, None, prefix + "/effect"))
            else:
                msg = f"'{rule['rule_id']}' trùng hoàn toàn điều kiện và hành động với '{prev_id}'"
                issues.append(Issue("L04", msg, None, prefix + "/when"))
        else:
            by_cond[cond_key] = (rule["rule_id"], effect_sig)

        prio_key = (*slot_key, rule["priority"])
        if prio_key in by_prio:
            prev_id, prev_eff = by_prio[prio_key]
            if prev_eff != effect_sig:
                msg = (
                    f"'{rule['rule_id']}' trùng mức ưu tiên priority={rule['priority']} với '{prev_id}' "
                    "trong cùng rule_slot nhưng hành động khác nhau"
                )
                issues.append(Issue("L04", msg, None, prefix + "/priority"))
        else:
            by_prio[prio_key] = (rule["rule_id"], effect_sig)

    return issues


def is_learned_rule(doc: Any) -> bool:
    return isinstance(doc, dict) and str(doc.get("rule_id", "")).startswith("lr_") and "trigger_kind" in doc
