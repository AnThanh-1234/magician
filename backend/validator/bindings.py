"""Kiểm tra chéo khi gắn policy vào vị trí tuyển dụng (DD-01 mục 8.7, J-rules).

| Luật | Nội dung |
| J01 | Job hợp lệ schema; mẫu, scoring policy, preset tồn tại;
|     | mỗi policy_slot của graph có approval policy cùng purpose; không gắn slot thừa |
| J02 | Literal trong 'when' (tier, cấp bậc) và open_levels phải tồn tại trong Scoring Policy của job |
| J03 | Job có người cho mọi relation mà policy dùng (vd. job.hiring_manager cần hiring_manager_id) |
"""

from __future__ import annotations

from typing import Any

from .policies import iter_assignees, when_literals
from .registry import Registry, default_registry
from .validate import Issue, schema_issues


def resolve_bindings(job: dict[str, Any], reg: Registry) -> tuple[dict[str, dict[str, Any] | None], list[Issue]]:
    """policy_slot → approval policy, theo thứ tự ưu tiên: gắn trực tiếp trong job > preset của job."""
    issues: list[Issue] = []
    bound: dict[str, dict[str, Any] | None] = {}
    preset_id = job.get("approval_preset")
    if preset_id is not None:
        preset = reg.approval_presets.get(preset_id)
        if preset is None:
            issues.append(Issue("J01", f"approval preset '{preset_id}' không tồn tại", None, "/approval_preset"))
        else:
            for slot, policy_id in preset["bindings"].items():
                bound[slot] = reg.latest_approval_policy(policy_id)
    for slot, ref in job.get("approval_policies", {}).items():
        policy = reg.approval_policies.get((ref["id"], ref["version"]))
        if policy is None:
            msg = f"approval policy '{ref['id']}' v{ref['version']} không tồn tại"
            issues.append(Issue("J01", msg, None, f"/approval_policies/{slot}"))
        bound[slot] = policy
    return bound, issues


def validate_job(job: Any, registry: Registry | None = None) -> list[Issue]:
    reg = registry or default_registry()
    issues = schema_issues(reg.validators["job"], job, "J01")
    if issues:
        return issues

    wf = job["workflow"]
    template = reg.templates.get((wf["template_id"], wf["version"]))
    if template is None:
        return [Issue("J01", f"mẫu agent '{wf['template_id']}' version {wf['version']} không tồn tại", None, "/workflow")]
    sp_ref = job["scoring_policy"]
    scoring = reg.scoring_policies.get((sp_ref["id"], sp_ref["version"]))
    if scoring is None:
        issues.append(Issue("J01", f"scoring policy '{sp_ref['id']}' v{sp_ref['version']} không tồn tại", None, "/scoring_policy"))

    # J01: mọi slot của graph có policy đúng purpose
    slots = {n["policy_slot"]: n for n in template["graph"]["nodes"] if n["type"] == "human_approval"}
    bound, bind_issues = resolve_bindings(job, reg)
    issues += bind_issues
    for slot, node in slots.items():
        policy = bound.get(slot)
        if slot not in bound:
            msg = f"policy_slot '{slot}' (node '{node['id']}') chưa được gắn approval policy"
            issues.append(Issue("J01", msg, None, "/approval_policies"))
        elif policy is not None and policy["purpose"] != node["purpose"]:
            msg = f"slot '{slot}' cần policy purpose={node['purpose']}, nhưng '{policy['policy_id']}' là {policy['purpose']}"
            issues.append(Issue("J01", msg, None, "/approval_policies"))
    for slot in sorted(set(bound) - set(slots)):
        issues.append(Issue("J01", f"slot '{slot}' không có trong graph của mẫu", None, "/approval_policies"))

    # J02: literal trong 'when' và open_levels khớp Scoring Policy
    if scoring is not None:
        tiers = {t["id"] for t in scoring["tiers"]}
        levels = {lvl["id"] for lvl in scoring.get("job_levels", [])}
        for i, lvl in enumerate(job["open_levels"]):
            if lvl not in levels:
                issues.append(Issue("J02", f"cấp '{lvl}' không có trong scoring policy (có: {sorted(levels)})", None, f"/open_levels/{i}"))
        cfg = reg.approval_when
        for slot, policy in bound.items():
            if policy is None:
                continue
            checks = ((cfg.get("tier_ref"), tiers, "tier"), (cfg.get("level_ref"), levels, "cấp bậc"))
            for ref, known, what in checks:
                if ref is None:
                    continue
                for value, path in when_literals(policy, ref):
                    if value not in known:
                        msg = f"'{policy['policy_id']}' (slot '{slot}') so sánh với {what} '{value}' không có trong scoring policy của job"
                        issues.append(Issue("J02", msg, None, f"/approval_policies/{slot}{path}"))

    # J03: job có người cho mọi relation được dùng
    for slot, policy in bound.items():
        if policy is None:
            continue
        for assignee, path in iter_assignees(policy):
            rel = assignee.get("relation")
            field = reg.relations.get(rel) if rel else None
            if field is None:
                continue
            value = job.get(field)
            if not value:
                msg = f"'{policy['policy_id']}' giao việc cho '{rel}' nhưng job chưa có '{field}'"
                issues.append(Issue("J03", msg, None, f"/approval_policies/{slot}{path}"))
    return issues


def is_job(doc: Any) -> bool:
    return isinstance(doc, dict) and "job_id" in doc and "workflow" in doc
