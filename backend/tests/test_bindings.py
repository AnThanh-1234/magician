"""Gắn policy vào vị trí tuyển dụng (DD-01 mục 8.7, J01–J03)."""

from __future__ import annotations

import json

import pytest

from validator import load_registry, validate_job
from validator.registry import CONTRACTS_DIR

JOBS = sorted(CONTRACTS_DIR.glob("domain_packs/*/examples/jobs/*.json"))
JOB = CONTRACTS_DIR / "domain_packs" / "hr" / "examples" / "jobs" / "job_backend_2026_014.json"


@pytest.fixture(scope="module")
def registry():
    return load_registry()


@pytest.fixture
def job():
    return json.loads(JOB.read_text(encoding="utf-8"))


def _rules(job, registry):
    return {i.rule for i in validate_job(job, registry)}


@pytest.mark.parametrize("path", JOBS, ids=lambda p: p.name)
def test_example_jobs_are_valid(path, registry):
    issues = validate_job(json.loads(path.read_text(encoding="utf-8")), registry)
    assert issues == [], "\n".join(map(str, issues))


@pytest.mark.parametrize("preset", ["apr_hr_only", "apr_hm_decides", "apr_hm_reviews_email", "apr_senior_extra_step"])
def test_every_preset_fits_the_template(job, registry, preset):
    """Ba công ty mẫu (DD-01 mục 13): cùng graph, chỉ đổi preset."""
    job["approval_preset"] = preset
    assert validate_job(job, registry) == []


def test_unknown_template_version(job, registry):
    job["workflow"]["version"] = "9.0.0"
    assert _rules(job, registry) == {"J01"}


def test_unknown_scoring_policy(job, registry):
    job["scoring_policy"]["version"] = 7
    assert _rules(job, registry) == {"J01"}


def test_every_slot_needs_a_policy(job, registry):
    del job["approval_preset"]
    assert _rules(job, registry) == {"J01"}


def test_policy_purpose_must_match_slot(job, registry):
    """Gắn policy duyệt quyết định vào điểm duyệt nội dung email: bước duyệt email sẽ biến mất."""
    job["approval_policies"] = {"hr_approve_email": {"id": "ap_hm_decides", "version": 1}}
    assert _rules(job, registry) == {"J01"}


def test_binding_for_unknown_slot(job, registry):
    job["approval_policies"] = {"ceo_review": {"id": "ap_hm_decides", "version": 1}}
    assert _rules(job, registry) == {"J01"}


def test_open_levels_must_exist_in_scoring_policy(job, registry):
    job["open_levels"].append("principal")
    assert _rules(job, registry) == {"J02"}


def test_when_literal_must_exist_in_scoring_policy(job, registry):
    """P4 so với cấp 'senior'; nếu scoring policy của job không có cấp senior thì điều kiện không bao giờ đúng."""
    sp = registry.scoring_policies[("sp_backend_developer", 1)]
    registry_copy = load_registry()
    registry_copy.scoring_policies[("sp_backend_developer", 1)] = {
        **sp,
        "job_levels": [lvl for lvl in sp["job_levels"] if lvl["id"] != "senior"],
    }
    job["approval_preset"] = "apr_senior_extra_step"
    assert _rules(job, registry_copy) == {"J02"}


def test_relation_needs_person_on_job(job, registry):
    del job["hiring_manager_id"]
    assert _rules(job, registry) == {"J03"}


def test_department_head_only_required_when_used(job, registry):
    del job["department_head_id"]
    assert validate_job(job, registry) == []  # P2 không dùng department.head
    job["approval_preset"] = "apr_senior_extra_step"
    assert _rules(job, registry) == {"J03"}
