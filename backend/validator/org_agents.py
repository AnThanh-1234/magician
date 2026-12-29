"""Kiểm tra Cây tổ chức động (ORG_UNITS / CUSTOM_ROLES) và Đa Agent theo phân vùng (Scoped Agents — DD-03, O01–O04).

| Luật | Nội dung |
| O01 | Hợp lệ org_hierarchy.schema.json hoặc scoped_agent.schema.json |
| O02 | Cây tổ chức hợp lệ: unit_id và role_id duy nhất, parent_unit_id tồn tại, không có chu trình, membership hợp lệ |
| O03 | Nguyên tắc quyền tối thiểu (Least Privilege) của Scoped Agent: pack & capability tồn tại; mọi tool_call trong workflow
|     | của Agent phải nằm gọn trong allowed_capabilities; không rò rỉ tiêu chí nhạy cảm trong charter_prompt |
| O04 | Phối hợp liên Agent (Event Handoff) phải là DAG: không tự subscribe sự kiện mình phát ra, không tạo chu trình A ↔ B |
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from .policy import find_sensitive_terms
from .registry import Registry, default_registry
from .validate import Issue, _json_path, schema_issues


def validate_org_hierarchy(doc: Any, registry: Registry | None = None) -> list[Issue]:
    reg = registry or default_registry()
    issues = schema_issues(reg.validators["org_hierarchy"], doc, "O01")
    if issues:
        return issues

    units: dict[str, dict[str, Any]] = {}
    for i, u in enumerate(doc["org_units"]):
        uid = u["unit_id"]
        if uid in units:
            issues.append(Issue("O02", f"unit_id '{uid}' bị trùng", None, _json_path(["org_units", i, "unit_id"])))
        units.setdefault(uid, u)

    roles: set[str] = set()
    for i, r in enumerate(doc["custom_roles"]):
        rid = r["role_id"]
        if rid in roles:
            issues.append(Issue("O02", f"role_id '{rid}' bị trùng", None, _json_path(["custom_roles", i, "role_id"])))
        roles.add(rid)

    for i, u in enumerate(doc["org_units"]):
        parent = u["parent_unit_id"]
        if parent is not None and parent not in units:
            msg = f"parent_unit_id '{parent}' của '{u['unit_id']}' không tồn tại"
            issues.append(Issue("O02", msg, None, _json_path(["org_units", i, "parent_unit_id"])))

    # Kiểm chu trình trên cây org_units
    for i, u in enumerate(doc["org_units"]):
        seen: set[str] = set()
        cur: str | None = u["unit_id"]
        while cur is not None and cur in units:
            if cur in seen:
                msg = f"cây org_units bị lặp vòng tại đơn vị '{u['unit_id']}'"
                issues.append(Issue("O02", msg, None, _json_path(["org_units", i, "parent_unit_id"])))
                break
            seen.add(cur)
            cur = units[cur]["parent_unit_id"]

    for i, m in enumerate(doc["memberships"]):
        if m["unit_id"] not in units:
            issues.append(Issue("O02", f"membership trỏ tới unit_id không tồn tại '{m['unit_id']}'", None, _json_path(["memberships", i])))
        if m["role_id"] not in roles:
            issues.append(Issue("O02", f"membership trỏ tới role_id không tồn tại '{m['role_id']}'", None, _json_path(["memberships", i])))
        if m.get("reports_to_user_id") == m["user_id"]:
            issues.append(Issue("O02", "người dùng không thể tự báo cáo cho chính mình", None, _json_path(["memberships", i])))

    return issues


def validate_scoped_agent(
    doc: Any,
    registry: Registry | None = None,
    org_hierarchy: dict[str, Any] | None = None,
    graph: dict[str, Any] | None = None,
) -> list[Issue]:
    reg = registry or default_registry()
    issues = schema_issues(reg.validators["scoped_agent"], doc, "O01")
    if issues:
        return issues

    if doc["pack"] not in reg.packs:
        issues.append(Issue("O03", f"pack '{doc['pack']}' không tồn tại", None, "/pack"))

    if org_hierarchy is not None:
        unit_ids = {u["unit_id"] for u in org_hierarchy.get("org_units", [])}
        if doc["org_unit_id"] not in unit_ids:
            issues.append(Issue("O03", f"org_unit_id '{doc['org_unit_id']}' không tồn tại trong cây tổ chức", None, "/org_unit_id"))

    terms = find_sensitive_terms(doc["charter_prompt"], reg.sensitive_terms)
    if terms:
        issues.append(Issue("O03", f"charter_prompt dùng tiêu chí nhạy cảm {terms}", None, "/charter_prompt"))

    allowed = set(doc["allowed_capabilities"])
    for i, cap in enumerate(doc["allowed_capabilities"]):
        if cap not in reg.capabilities:
            issues.append(Issue("O03", f"capability '{cap}' không có trong registry", None, _json_path(["allowed_capabilities", i])))

    target_graph = graph
    if target_graph is None:
        found = reg.example_graphs.get(doc["workflow_id"])
        if found is not None:
            target_graph = found[1]

    if target_graph is not None:
        graph_profile = target_graph.get("execution_profile", "enterprise")
        if doc["execution_profile"] != graph_profile:
            msg = f"agent chạy chế độ '{doc['execution_profile']}' khác workflow ('{graph_profile}')"
            issues.append(Issue("O03", msg, None, "/execution_profile"))
        for node in target_graph.get("nodes", []):
            if node.get("type") == "tool_call" and node["capability"] not in allowed:
                msg = (
                    f"vi phạm quyền tối thiểu: workflow dùng '{node['capability']}' ở node '{node['id']}' "
                    "nhưng không nằm trong allowed_capabilities của Agent"
                )
                issues.append(Issue("O03", msg, node["id"], "/allowed_capabilities"))

    # O04 mức đơn lẻ: không tự subscribe sự kiện do chính mình phát ra
    handoff = doc["handoff"]
    self_loop = sorted(set(handoff["subscribes_to_events"]) & set(handoff["emits_events"]))
    if self_loop:
        issues.append(Issue("O04", f"Agent tự đăng ký sự kiện handoff do chính mình phát ra: {self_loop}", None, "/handoff"))

    return issues


def validate_agent_topology(
    agents: list[dict[str, Any]],
    registry: Registry | None = None,
    org_hierarchy: dict[str, Any] | None = None,
) -> list[Issue]:
    """Kiểm tra toàn bộ đội Scoped Agents trong tenant: O03 cho từng Agent + O04 chống vòng lặp handoff A ↔ B."""
    reg = registry or default_registry()
    issues: list[Issue] = []
    seen_ids: set[str] = set()
    emitters: dict[str, list[str]] = defaultdict(list)
    subscribers: dict[str, list[str]] = defaultdict(list)

    for idx, agent in enumerate(agents):
        prefix = f"/agents/{idx}"
        a_issues = validate_scoped_agent(agent, reg, org_hierarchy=org_hierarchy)
        issues.extend(Issue(i.rule, i.message, i.node_id, prefix + i.path) for i in a_issues)
        if any(i.rule == "O01" for i in a_issues):
            continue
        aid = agent["agent_id"]
        if aid in seen_ids:
            issues.append(Issue("O04", f"trùng agent_id '{aid}'", None, prefix + "/agent_id"))
        seen_ids.add(aid)
        for ev in agent["handoff"]["emits_events"]:
            emitters[ev].append(aid)
        for ev in agent["handoff"]["subscribes_to_events"]:
            subscribers[ev].append(aid)

    # Dựng đồ thị chuyển giao Agent A → Agent B qua sự kiện handoff chung
    adj: dict[str, set[str]] = defaultdict(set)
    for ev, srcs in emitters.items():
        for src in srcs:
            for dst in subscribers.get(ev, []):
                adj[src].add(dst)

    WHITE, GREY, BLACK = 0, 1, 2
    color = {aid: WHITE for aid in seen_ids}
    for start in sorted(seen_ids):
        if color[start] != WHITE:
            continue
        stack = [(start, iter(sorted(adj[start])))]
        color[start] = GREY
        while stack:
            cur, it = stack[-1]
            nxt = next(it, None)
            if nxt is None:
                color[cur] = BLACK
                stack.pop()
            elif color.get(nxt) == GREY:
                msg = f"phát hiện vòng lặp handoff liên Agent: '{cur}' → '{nxt}' (cấm chu trình vô hạn)"
                issues.append(Issue("O04", msg, None, "/agents"))
                color[nxt] = BLACK
            elif color.get(nxt) == WHITE:
                color[nxt] = GREY
                stack.append((nxt, iter(sorted(adj[nxt]))))

    return issues


def is_org_hierarchy(doc: Any) -> bool:
    return isinstance(doc, dict) and str(doc.get("org_id", "")).startswith("org_") and "org_units" in doc


def is_scoped_agent(doc: Any) -> bool:
    return isinstance(doc, dict) and str(doc.get("agent_id", "")).startswith("agt_") and "charter_prompt" in doc
