"""Kiểm tra contracts/: mẫu hợp lệ phải pass, mẫu sai phải bị bắt đúng luật, README phải khớp file mẫu."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from validator import (
    load_registry,
    validate_approval_policy,
    validate_approval_preset,
    validate_graph,
    validate_scoring_policy,
    validate_tier_preset,
)
from validator.registry import CONTRACTS_DIR, REPO_ROOT

PACKS_DIR = CONTRACTS_DIR / "domain_packs"
VALID_EXAMPLES = sorted(PACKS_DIR.glob("*/examples/*.json"))
INVALID_DIRS = sorted(PACKS_DIR.glob("*/examples/invalid"))
POLICY_FILES = [
    (folder, check)
    for folder, check in (
        ("scoring_policies", validate_scoring_policy),
        ("tier_presets", validate_tier_preset),
        ("approval_policies", validate_approval_policy),
        ("approval_presets", validate_approval_preset),
    )
]


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _invalid_cases():
    for d in INVALID_DIRS:
        expected = _load(d / "expected.json")
        for name, meta in expected.items():
            yield pytest.param(d / name, meta["rule"], id=f"{d.parent.parent.name}/{name}")


@pytest.fixture(scope="module")
def registry():
    return load_registry()


def test_registry_separates_core_and_domain_packs(registry):
    assert registry.packs[0] == "core"
    assert "hr" in registry.packs
    assert registry.capabilities["email.send"].side_effect == "external"
    assert registry.capabilities["email.send"].pack == "core"
    assert registry.capabilities["candidate.update_status"].side_effect == "internal"
    assert registry.capabilities["candidate.update_status"].pack == "hr"
    assert registry.type_pack["ArtifactRef"] == "core"
    assert registry.type_pack["CvDocument"] == "hr"
    assert registry.context_scopes == {"job": "JobContext"}


def test_screening_result_routes_match_pack(registry):
    """Graph rẽ nhánh theo ScreeningResult.route; tập giá trị phải đúng bằng route mà pack khai báo."""
    enum = registry.types["ScreeningResult"]["properties"]["route"]["enum"]
    assert set(enum) == registry.routes
    assert registry.system_routes <= registry.routes


@pytest.mark.parametrize("path", VALID_EXAMPLES, ids=lambda p: p.name)
def test_valid_examples_pass(path, registry):
    issues = validate_graph(_load(path), registry)
    assert issues == [], "\n".join(map(str, issues))


@pytest.mark.parametrize("path,rule", list(_invalid_cases()))
def test_invalid_examples_are_caught_by_expected_rule(path, rule, registry):
    issues = validate_graph(_load(path), registry)
    rules = {i.rule for i in issues}
    assert rule in rules, f"mong đợi {rule}, nhận được: " + "; ".join(map(str, issues))


def test_every_invalid_file_is_listed_in_expected():
    for d in INVALID_DIRS:
        listed = set(_load(d / "expected.json"))
        on_disk = {p.name for p in d.glob("*.json")} - {"expected.json"}
        assert on_disk == listed


def test_every_rule_has_an_invalid_example():
    covered = {meta["rule"] for d in INVALID_DIRS for meta in _load(d / "expected.json").values()}
    assert covered == {f"V{n:02d}" for n in range(1, 12)}


def test_readme_example_matches_contract_file():
    """Chống trôi tài liệu: mẫu trong README (SAD mục 6.1) phải giống hệt file trong contracts/."""
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    section = readme.split("### 6.1.", 1)[1]
    block = re.search(r"```json\n(.*?)```", section, re.S)
    assert block, "không tìm thấy khối JSON ở README mục 6.1"
    example = _load(PACKS_DIR / "hr" / "examples" / "hr_screening.v1_6.json")
    assert json.loads(block.group(1)) == example


@pytest.mark.parametrize(
    "path,check",
    [
        pytest.param(path, check, id=f"{folder}/{path.name}")
        for folder, check in POLICY_FILES
        for path in sorted(PACKS_DIR.glob(f"*/{folder}/*.json"))
    ],
)
def test_policies_and_presets_in_packs_pass(path, check, registry):
    issues = check(_load(path), registry)
    assert issues == [], "\n".join(map(str, issues))
