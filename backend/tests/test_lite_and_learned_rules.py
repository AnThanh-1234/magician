"""Kiểm tra kiến trúc 2 gói (Lite vs. Enterprise), Learned Rules (L01–L04) và cấu hình Enterprise BYOK (B01–B03)."""

from __future__ import annotations

import copy
import json

import pytest

from validator import (
    load_registry,
    validate_byok_config,
    validate_graph,
    validate_learned_rule,
    validate_learned_rule_set,
    validate_template,
)
from validator.__main__ import detect, main
from validator.registry import CONTRACTS_DIR

ORDER_PACK = CONTRACTS_DIR / "domain_packs" / "order_inbox"
LITE_GRAPH = ORDER_PACK / "examples" / "poultry_order_lite.v1_7.json"
LITE_TEMPLATE = ORDER_PACK / "templates" / "tpl_chat_order_book_schedule.json"
LEARNED_RULE = ORDER_PACK / "examples" / "learned_rules" / "lr_credit_or_bulk_order.json"
BYOK_CONFIG = CONTRACTS_DIR / "domain_packs" / "hr" / "examples" / "runtime" / "byok_enterprise_anthropic.json"


def _load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _rules(issues):
    return {i.rule for i in issues}


def _node(g, nid):
    return next(n for n in g["nodes"] if n["id"] == nid)


@pytest.fixture(scope="module")
def registry():
    return load_registry()


@pytest.fixture
def lite_graph():
    return _load(LITE_GRAPH)


@pytest.fixture
def lr():
    return _load(LEARNED_RULE)


@pytest.fixture
def byok():
    return _load(BYOK_CONFIG)


# --------------------------------------------------------------------------- Lite profile & V09


def test_lite_order_graph_and_template_are_valid(lite_graph, registry):
    assert validate_graph(lite_graph, registry) == []
    assert validate_template(_load(LITE_TEMPLATE), registry) == []
    assert main([str(LITE_GRAPH), str(LITE_TEMPLATE), str(LEARNED_RULE), str(BYOK_CONFIG)]) == 0


def test_lite_profile_still_blocks_non_whitelisted_external_capability(lite_graph, registry):
    """Ngay cả ở gói Lite, capability không có lite_auto_allowed (vd. email.send) vẫn bắt buộc duyệt trước."""
    rec = _node(lite_graph, "reply_ask_missing")
    rec["capability"] = "email.send"
    rec["input_mapping"] = {"email": {"value": {"artifact_id": "a1", "version": 1}, "type": "object"}}
    assert "V09" in _rules(validate_graph(lite_graph, registry))


def test_enterprise_profile_rejects_lite_auto_execution(lite_graph, registry):
    """Cùng đồ thị nhưng chuyển sang enterprise thì mọi thao tác external phải có human_approval."""
    lite_graph["execution_profile"] = "enterprise"
    assert "V09" in _rules(validate_graph(lite_graph, registry))


def test_lite_reversible_action_requires_notify_undo_node(lite_graph, registry):
    del _node(lite_graph, "record_sheet")["notify_undo_node"]
    assert _rules(validate_graph(lite_graph, registry)) == {"V09"}


def test_notify_undo_node_must_be_owner_notification_and_downstream(lite_graph, registry):
    g1 = copy.deepcopy(lite_graph)
    _node(g1, "record_sheet")["notify_undo_node"] = "reply_confirm_customer"
    assert _rules(validate_graph(g1, registry)) == {"V09"}

    g2 = copy.deepcopy(lite_graph)
    _node(g2, "schedule_prep")["notify_undo_node"] = "reply_ask_missing"  # nhánh khác
    assert "V09" in _rules(validate_graph(g2, registry))


def test_duplicate_rule_slot_caught_by_v02(lite_graph, registry):
    _node(lite_graph, "ask_owner_special_case")["rule_slot"] = "order_exception_gate"
    assert _rules(validate_graph(lite_graph, registry)) == {"V02"}


# --------------------------------------------------------------------------- Learned Rules (L01–L04)


def test_learned_rule_example_passes_and_autodetects(lr, registry):
    kind, check = detect(lr)
    assert kind == "learned rule"
    assert check(lr, registry) == []


def test_learned_rule_schema_and_pack_check(lr, registry):
    bad = copy.deepcopy(lr)
    del bad["trigger_kind"]
    assert _rules(validate_learned_rule(bad, registry)) == {"L01"}

    lr["scope"]["pack"] = "unknown_pack"
    assert _rules(validate_learned_rule(lr, registry)) == {"L01"}


def test_learned_rule_checks_slot_and_ast_types_against_graph(lr, registry):
    bad_slot = copy.deepcopy(lr)
    bad_slot["scope"]["rule_slot"] = "missing_slot"
    assert _rules(validate_learned_rule(bad_slot, registry)) == {"L02"}

    bad_type = copy.deepcopy(lr)
    bad_type["when"]["args"][1]["right"] = {"value": "muoi_con", "type": "string"}
    assert _rules(validate_learned_rule(bad_type, registry)) == {"L02"}


def test_learned_rule_blocks_sensitive_criteria(lr, registry):
    lr["title"] = "Ưu tiên khách hàng nữ dưới 25 tuổi"
    assert _rules(validate_learned_rule(lr, registry)) == {"L02"}


def test_learned_rule_cannot_override_to_invalid_route_or_bypass_content_approval(lr, lite_graph, registry):
    bad_route = copy.deepcopy(lr)
    bad_route["effect"]["target_route"] = "ship_for_free_without_logging"
    assert _rules(validate_learned_rule(bad_route, registry)) == {"L03"}

    # Gắn rule_slot vào điểm duyệt nội dung (purpose=content) phải bị chặn bởi L03
    hr_graph = _load(CONTRACTS_DIR / "domain_packs" / "hr" / "examples" / "hr_screening.v1_6.json")
    _node(hr_graph, "hr_approve_email")["rule_slot"] = "content_slot"
    bypass_rule = copy.deepcopy(lr)
    bypass_rule["execution_profile"] = "enterprise"
    bypass_rule["scope"] = {"pack": "hr", "workflow_id": "wf_hr_screening", "rule_slot": "content_slot"}
    bypass_rule["when"] = {
        "operator": "greater_than",
        "left": {"ref": "nodes.score_cv.output.score", "type": "number"},
        "right": {"value": 90, "type": "number"},
    }
    bypass_rule["effect"] = {"action": "require_escalation"}
    assert "L03" in _rules(validate_learned_rule(bypass_rule, registry, graph=hr_graph))


def test_learned_rule_set_detects_conflicts_and_priority_clashes(lr, registry):
    conflicting = copy.deepcopy(lr)
    conflicting["rule_id"] = "lr_auto_accept_credit"
    conflicting["priority"] = 90
    conflicting["effect"] = {"action": "override_route", "target_route": "auto_fulfill"}
    assert _rules(validate_learned_rule_set([lr, conflicting], registry)) == {"L04"}

    same_prio = copy.deepcopy(lr)
    same_prio["rule_id"] = "lr_ask_deposit"
    same_prio["when"] = {
        "operator": "greater_than",
        "left": {"ref": "nodes.extract_order.output.quantity", "type": "number"},
        "right": {"value": 20, "type": "number"},
    }
    same_prio["effect"] = {"action": "ask_clarification", "message_template": "Anh/chị vui lòng đặt cọc 50% cho đơn sỉ."}
    assert _rules(validate_learned_rule_set([lr, same_prio], registry)) == {"L04"}


# --------------------------------------------------------------------------- Enterprise BYOK & On-Premise (B01–B03)


def test_byok_config_passes_and_rejects_raw_secret_or_lite_profile(byok, registry):
    assert validate_byok_config(byok, registry) == []

    leaked = copy.deepcopy(byok)
    leaked["credentials_ref"]["masked_hint"] = "sk-ant-api03-RAW_SECRET_KEY_1234567890"
    assert _rules(validate_byok_config(leaked, registry)) == {"B01"}

    lite_byok = copy.deepcopy(byok)
    lite_byok["execution_profile"] = "lite"
    assert _rules(validate_byok_config(lite_byok, registry)) == {"B01"}


def test_byok_local_vllm_allowed_over_lan_in_self_hosted_but_https_required_on_cloud(byok, registry):
    on_prem_vllm = copy.deepcopy(byok)
    on_prem_vllm["provider"] = "openai_compatible_local"
    on_prem_vllm["deployment_mode"] = "self_hosted_docker"
    on_prem_vllm["base_url"] = "http://vllm.lan.internal:8000/v1"
    assert validate_byok_config(on_prem_vllm, registry) == []

    cloud_http = copy.deepcopy(on_prem_vllm)
    cloud_http["deployment_mode"] = "cloud_saas"
    assert _rules(validate_byok_config(cloud_http, registry)) == {"B02"}

    missing_url = copy.deepcopy(on_prem_vllm)
    missing_url["base_url"] = None
    assert _rules(validate_byok_config(missing_url, registry)) == {"B02"}


def test_byok_verified_requires_structured_output_ping(byok, registry):
    byok["verification"]["structured_output_check_passed"] = False
    assert _rules(validate_byok_config(byok, registry)) == {"B03"}
