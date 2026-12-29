"""Kiểm tra Cây tổ chức động (ORG_UNITS / CUSTOM_ROLES) và Đa Agent theo phân vùng (Scoped Agents — O01–O04)."""

from __future__ import annotations

import copy
import json

import pytest

from validator import (
    load_registry,
    validate_agent_topology,
    validate_approval_policy,
    validate_org_hierarchy,
    validate_scoped_agent,
)
from validator.__main__ import main
from validator.registry import CONTRACTS_DIR

ORG_DIR = CONTRACTS_DIR / "domain_packs" / "order_inbox" / "examples" / "org"
ORG_FILE = ORG_DIR / "org_poultry_company.json"
SALES_AGENT = ORG_DIR / "agent_sales_intake.json"
WAREHOUSE_AGENT = ORG_DIR / "agent_warehouse_dispatch.json"


def _load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _rules(issues):
    return {i.rule for i in issues}


@pytest.fixture(scope="module")
def registry():
    return load_registry()


@pytest.fixture
def org():
    return _load(ORG_FILE)


@pytest.fixture
def sales_agent():
    return _load(SALES_AGENT)


@pytest.fixture
def warehouse_agent():
    return _load(WAREHOUSE_AGENT)


def test_example_org_and_scoped_agents_pass(org, sales_agent, warehouse_agent, registry):
    assert validate_org_hierarchy(org, registry) == []
    assert validate_scoped_agent(sales_agent, registry, org_hierarchy=org) == []
    assert validate_scoped_agent(warehouse_agent, registry, org_hierarchy=org) == []
    assert validate_agent_topology([sales_agent, warehouse_agent], registry, org_hierarchy=org) == []
    assert main([str(ORG_FILE), str(SALES_AGENT), str(WAREHOUSE_AGENT)]) == 0


def test_org_hierarchy_catches_cycle_and_missing_parent(org, registry):
    cyclic = copy.deepcopy(org)
    cyclic["org_units"][0]["parent_unit_id"] = "unit_sales"  # unit_company → unit_sales → unit_company
    assert _rules(validate_org_hierarchy(cyclic, registry)) == {"O02"}

    bad_role = copy.deepcopy(org)
    bad_role["memberships"][1]["role_id"] = "role_unknown"
    assert _rules(validate_org_hierarchy(bad_role, registry)) == {"O02"}


def test_scoped_agent_enforces_least_privilege_against_workflow(sales_agent, org, registry):
    """Agent Bán hàng bị thu hồi quyền sheet.append_row nhưng workflow vẫn gọi → bị O03 chặn."""
    sales_agent["allowed_capabilities"].remove("sheet.append_row")
    assert _rules(validate_scoped_agent(sales_agent, registry, org_hierarchy=org)) == {"O03"}


def test_scoped_agent_blocks_sensitive_charter_and_missing_unit(sales_agent, org, registry):
    bad_unit = copy.deepcopy(sales_agent)
    bad_unit["org_unit_id"] = "unit_accounting"
    assert _rules(validate_scoped_agent(bad_unit, registry, org_hierarchy=org)) == {"O03"}

    biased = copy.deepcopy(sales_agent)
    biased["charter_prompt"] = "Chỉ nhận đơn từ khách hàng có quê quán ở Hà Nội và giới tính nữ."
    assert _rules(validate_scoped_agent(biased, registry, org_hierarchy=org)) == {"O03"}


def test_agent_topology_blocks_handoff_cycle(sales_agent, warehouse_agent, org, registry):
    """Cấm vòng lặp vô hạn: Sales → handoff.order_confirmed → Warehouse → handoff.stock_check → Sales."""
    sales_agent["handoff"]["subscribes_to_events"] = ["handoff.stock_check"]
    warehouse_agent["handoff"]["emits_events"] = ["handoff.stock_check"]
    assert _rules(validate_agent_topology([sales_agent, warehouse_agent], registry, org_hierarchy=org)) == {"O04"}


def test_approval_policy_supports_dynamic_org_selector(registry):
    policy = {
        "policy_id": "ap_dynamic_manager",
        "version": 1,
        "purpose": "decision",
        "title": "Leo lên cấp quản lý trực tiếp hoặc trưởng phân vùng",
        "steps": [
            {
                "id": "unit_head_pick",
                "title": "Trưởng phân vùng duyệt",
                "assignees": {"org_selector": "head_of_unit"},
                "fallback": {"org_selector": "manager_of_owner"},
                "mode": "any",
                "ttl_hours": 24,
                "on_timeout": {
                    "action": "escalate",
                    "to": {"org_selector": "custom_role_in_unit", "custom_role": "role_shop_owner"},
                    "ttl_hours": 12,
                },
            }
        ],
        "if_no_step_applies": "approve",
    }
    assert validate_approval_policy(policy, registry) == []
