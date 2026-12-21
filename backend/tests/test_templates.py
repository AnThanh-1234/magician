"""Mẫu agent (SAD 5.6): mẫu trong pack phải hợp lệ; các lỗi T01–T03 phải bị bắt."""

from __future__ import annotations

import copy
import json

import pytest

from validator import load_registry, validate_template
from validator.registry import CONTRACTS_DIR

TEMPLATES = sorted(CONTRACTS_DIR.glob("domain_packs/*/templates/*.json"))
HR_TEMPLATE = CONTRACTS_DIR / "domain_packs" / "hr" / "templates" / "tpl_hr_screening_invite.json"


@pytest.fixture(scope="module")
def registry():
    return load_registry()


@pytest.fixture
def tpl():
    return json.loads(HR_TEMPLATE.read_text(encoding="utf-8"))


def _param(t, pid):
    return next(p for p in t["parameters"] if p["id"] == pid)


def _rules(t, registry):
    return {i.rule for i in validate_template(t, registry)}


@pytest.mark.parametrize("path", TEMPLATES, ids=lambda p: p.name)
def test_templates_in_packs_are_valid(path, registry):
    issues = validate_template(json.loads(path.read_text(encoding="utf-8")), registry)
    assert issues == [], "\n".join(map(str, issues))


def test_template_schema_error(tpl, registry):
    del tpl["parameters"][0]["question"]
    assert _rules(tpl, registry) == {"T01"}


def test_unknown_pack(tpl, registry):
    tpl["pack"] = "sales"
    assert _rules(tpl, registry) == {"T01"}


def test_graph_errors_are_reported(tpl, registry):
    send = next(n for n in tpl["graph"]["nodes"] if n["id"] == "send_email")
    del send["requires_approval"]
    issues = validate_template(tpl, registry)
    assert "V09" in {i.rule for i in issues}
    assert all(i.path.startswith("/graph") for i in issues if i.rule == "V09")


def test_default_must_match_graph(tpl, registry):
    _param(tpl, "approval_mode")["default"] = "single"
    assert _rules(tpl, registry) == {"T02"}


def test_default_must_match_schema(tpl, registry):
    # 'single' hợp lệ với graph schema nhưng không nằm trong lựa chọn của câu hỏi này
    _param(tpl, "approval_mode")["schema"] = {"enum": ["batch"]}
    _param(tpl, "approval_mode")["default"] = "single"
    node = next(n for n in tpl["graph"]["nodes"] if n["id"] == "hr_approve_email")
    node["approval_mode"] = "single"
    assert _rules(tpl, registry) == {"T02"}


def test_target_pointer_must_exist(tpl, registry):
    _param(tpl, "approval_mode")["target"]["pointer"] = "/does_not_exist"
    assert "T02" in _rules(tpl, registry)


def test_target_node_must_exist(tpl, registry):
    _param(tpl, "approval_mode")["target"]["node"] = "approve_everything"
    assert "T02" in _rules(tpl, registry)


def test_duplicate_parameter_id(tpl, registry):
    tpl["parameters"].append(copy.deepcopy(_param(tpl, "approval_mode")))
    assert "T02" in _rules(tpl, registry)


def test_preset_option_must_exist(tpl, registry):
    _param(tpl, "approval_preset")["options"].append("apr_ceo_decides")
    assert _rules(tpl, registry) == {"T02"}


def test_preset_default_must_be_an_option(tpl, registry):
    _param(tpl, "tier_preset")["default"] = "tp_5_tiers"
    assert _rules(tpl, registry) == {"T02"}


def test_approval_preset_must_cover_every_slot(tpl, registry):
    """Thêm một điểm duyệt vào graph mà preset không gắn policy cho nó."""
    node = next(n for n in tpl["graph"]["nodes"] if n["id"] == "shortlist_review")
    node["policy_slot"] = "hm_shortlist"
    assert _rules(tpl, registry) == {"T03"}


def test_graph_with_approvals_needs_approval_question(tpl, registry):
    tpl["parameters"] = [p for p in tpl["parameters"] if p["id"] != "approval_preset"]
    assert _rules(tpl, registry) == {"T03"}


@pytest.mark.parametrize(
    "custom",
    [
        {"removable_nodes": ["notify_ceo"]},
        {"removable_nodes": ["mark_talent_pool"]},  # 2 cạnh vào (hold, timed_out)
        {"removable_nodes": ["parse_cv"]},  # entry của foreach
        {"editable_fields": {"score_cv": ["prompt_template_v9"]}},
        {"editable_fields": {"score_cv": ["type"]}},
    ],
    ids=["unknown_node", "multi_in_edges", "foreach_entry", "unknown_field", "locked_field"],
)
def test_customization_checked(tpl, registry, custom):
    tpl["customization"] = custom
    assert _rules(tpl, registry) == {"T02"}


def test_tenant_variable_needs_a_question(tpl, registry):
    tpl["parameters"] = [p for p in tpl["parameters"] if p["id"] != "company_name"]
    assert _rules(tpl, registry) == {"T03"}


def test_connector_required_for_provider_capability(tpl, registry):
    tpl["parameters"] = [p for p in tpl["parameters"] if p["kind"] != "connector"]
    assert _rules(tpl, registry) == {"T03"}


def test_connector_for_unused_capability(tpl, registry):
    _param(tpl, "mailbox")["capabilities"].append("calendar.book")
    assert _rules(tpl, registry) == {"T03"}
