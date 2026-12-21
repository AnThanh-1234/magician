"""Scoring Policy (S01–S06), Tier Preset, Approval Policy (A01–A04) và Approval Preset (DD-01 mục 6.7, 8.7)."""

from __future__ import annotations

import copy
import json

import pytest

from validator import (
    load_registry,
    validate_approval_policy,
    validate_approval_preset,
    validate_scoring_policy,
    validate_tier_preset,
)
from validator.policy import find_sensitive_terms, normalize_tokens
from validator.registry import CONTRACTS_DIR

HR = CONTRACTS_DIR / "domain_packs" / "hr"
TERMS = ["gioi tinh", "tuoi", "age", "nam sinh", "que quan", "anh chan dung"]


def _load(rel: str):
    return json.loads((HR / rel).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def registry():
    return load_registry()


@pytest.fixture
def sp():
    return _load("scoring_policies/sp_backend_developer.json")


@pytest.fixture
def hm_policy():
    return _load("approval_policies/ap_hm_decides.json")


@pytest.fixture
def content_policy():
    return _load("approval_policies/ap_recruiter_sends.json")


def _rules(issues):
    return {i.rule for i in issues}


# --------------------------------------------------------------------------- từ nhạy cảm


def test_normalize_removes_vietnamese_diacritics():
    assert normalize_tokens("Năm_sinh Đà Nẵng") == ["nam", "sinh", "da", "nang"]


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Ưu tiên ứng viên dưới 30 tuổi", ["tuoi"]),
        ("Giới tính: Nam", ["gioi tinh"]),
        ("birth_year", []),  # 'birth' không có trong TERMS rút gọn của test này
        ("max_age", ["age"]),
        ("Quê quán Hà Nội", ["que quan"]),
        ("Nộp kèm ảnh chân dung", ["anh chan dung"]),
    ],
)
def test_find_sensitive_terms(text, expected):
    assert find_sensitive_terms(text, TERMS) == expected


@pytest.mark.parametrize(
    "text",
    [
        "Có ít nhất 2 năm kinh nghiệm Python",
        "Thành thạo tiếng Anh",  # 'anh' đứng một mình không phải 'ảnh chân dung'
        "Đã làm trang web (page) cho khách hàng",  # 'page' không khớp 'age'
        "Năm kinh nghiệm",  # 'năm' không khớp 'năm sinh'
    ],
)
def test_no_false_positive(text):
    assert find_sensitive_terms(text, TERMS) == []


# --------------------------------------------------------------------------- scoring policy


def test_scoring_schema_error(sp, registry):
    del sp["criteria"][0]["anchors"]
    assert _rules(validate_scoring_policy(sp, registry)) == {"S01"}


def test_scale_must_be_consecutive(sp, registry):
    sp["scale"][3]["value"] = 4
    assert "S02" in _rules(validate_scoring_policy(sp, registry))


def test_every_level_needs_an_anchor(sp, registry):
    del sp["criteria"][1]["anchors"]["3"]
    assert _rules(validate_scoring_policy(sp, registry)) == {"S02"}


def test_group_weights_sum_to_100(sp, registry):
    sp["groups"][0]["weight"] = 40
    assert _rules(validate_scoring_policy(sp, registry)) == {"S03"}


def test_criteria_weights_sum_to_100_within_group(sp, registry):
    sp["criteria"][1]["weight"] = 30  # web_framework trong nhóm technical
    assert _rules(validate_scoring_policy(sp, registry)) == {"S03"}


def test_criterion_must_belong_to_existing_group(sp, registry):
    sp["criteria"][5]["group"] = "soft_skills"
    assert "S03" in _rules(validate_scoring_policy(sp, registry))


def test_tiers_must_decrease_and_cover_zero(sp, registry):
    sp["tiers"][2]["min_score"] = 70  # C ≥ 70 nhưng B chỉ ≥ 65
    sp["tiers"][3]["min_score"] = 10
    issues = validate_scoring_policy(sp, registry)
    assert _rules(issues) == {"S04"}
    assert len(issues) == 2


def test_tier_route_must_exist_in_pack(sp, registry):
    sp["tiers"][0]["route"] = "fast_track"
    assert _rules(validate_scoring_policy(sp, registry)) == {"S04"}


def test_tier_cannot_use_system_route(sp, registry):
    sp["tiers"][1]["route"] = "manual_review"
    assert _rules(validate_scoring_policy(sp, registry)) == {"S04"}


def test_knockout_must_send_to_hold_or_reject(sp, registry):
    sp["knockouts"][0]["on_fail"] = "A"
    assert _rules(validate_scoring_policy(sp, registry)) == {"S05"}


def test_knockout_level_within_scale(sp, registry):
    sp["knockouts"][0]["min_level"] = 4
    assert _rules(validate_scoring_policy(sp, registry)) == {"S05"}


def test_job_level_requires_known_criterion(sp, registry):
    sp["job_levels"][0]["requirements"]["kubernetes"] = 1
    assert _rules(validate_scoring_policy(sp, registry)) == {"S05"}


@pytest.mark.parametrize(
    "mutate",
    [
        lambda p: p["criteria"][0].update(description="Ứng viên nam, dưới 28 tuổi"),
        lambda p: p["criteria"][5]["anchors"].update({"3": "Quê quán Hà Nội"}),
        lambda p: p["tiers"][0].update(label="Ưu tiên giới tính nữ"),
    ],
    ids=["description", "anchor", "tier_label"],
)
def test_sensitive_terms_blocked_everywhere(sp, registry, mutate):
    mutate(sp)
    assert _rules(validate_scoring_policy(sp, registry)) == {"S06"}


def test_tier_preset_rules(registry):
    preset = _load("tier_presets/tp_3_tiers.json")
    assert validate_tier_preset(preset, registry) == []
    preset["tiers"][2]["min_score"] = 20
    assert _rules(validate_tier_preset(preset, registry)) == {"S04"}


# --------------------------------------------------------------------------- approval policy


def test_approval_schema_error(hm_policy, registry):
    hm_policy["steps"][0]["mode"] = "majority"
    assert _rules(validate_approval_policy(hm_policy, registry)) == {"A01"}


def test_decision_policy_requires_fallback_behaviour(hm_policy, registry):
    del hm_policy["if_no_step_applies"]
    assert _rules(validate_approval_policy(hm_policy, registry)) == {"A01"}


def test_quorum_requires_min_approvals(hm_policy, registry):
    hm_policy["steps"][0]["mode"] = "quorum"
    assert _rules(validate_approval_policy(hm_policy, registry)) == {"A01"}


def test_content_policy_cannot_be_skipped_by_condition(content_policy, registry):
    """Bất biến: duyệt nội dung trước khi gửi ra ngoài không được bỏ qua bằng 'when'."""
    content_policy["steps"][0]["when"] = {
        "operator": "equals",
        "left": {"ref": "item.screening.route", "type": "string"},
        "right": {"value": "review", "type": "string"},
    }
    assert _rules(validate_approval_policy(content_policy, registry)) == {"A02"}


def test_content_policy_needs_at_least_one_step(content_policy, registry):
    content_policy["steps"] = []
    assert _rules(validate_approval_policy(content_policy, registry)) == {"A01"}


def test_unknown_relation(hm_policy, registry):
    hm_policy["steps"][0]["assignees"] = {"relation": "job.ceo"}
    assert _rules(validate_approval_policy(hm_policy, registry)) == {"A03"}


def test_escalate_must_go_to_someone_else(hm_policy, registry):
    hm_policy["steps"][0]["on_timeout"]["to"] = {"relation": "job.hiring_manager"}
    assert _rules(validate_approval_policy(hm_policy, registry)) == {"A03"}


def test_editable_only_for_content(hm_policy, registry):
    hm_policy["steps"][0]["editable"] = True
    assert _rules(validate_approval_policy(hm_policy, registry)) == {"A03"}


@pytest.mark.parametrize(
    "when",
    [
        {"operator": "equals", "left": {"ref": "item.cv.email", "type": "string"}, "right": {"value": "x", "type": "string"}},
        {"operator": "equals", "left": {"ref": "item.screening.score", "type": "string"}, "right": {"value": "80", "type": "string"}},
        {
            "operator": "in",
            "left": {"ref": "item.screening.route", "type": "string"},
            "right": {"value": ["advance", "vip"], "type": "array"},
        },
        {"operator": "greater_than", "left": {"ref": "item.screening.tier", "type": "string"}, "right": {"value": "B", "type": "string"}},
    ],
    ids=["ref_not_allowed", "wrong_type", "literal_not_in_enum", "ordering_on_string"],
)
def test_when_is_type_checked(hm_policy, registry, when):
    hm_policy["steps"][0]["when"] = when
    assert _rules(validate_approval_policy(hm_policy, registry)) == {"A04"}


def test_preset_must_point_to_existing_policy(registry):
    preset = _load("approval_presets/apr_hm_decides.json")
    preset = copy.deepcopy(preset)
    preset["bindings"]["shortlist_review"] = "ap_does_not_exist"
    assert _rules(validate_approval_preset(preset, registry)) == {"A03"}
