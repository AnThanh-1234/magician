"""Kiểm tra các contract runtime của Phase 0: Artifact, Approval Manifest, Config Snapshot và Outbox Events."""

from __future__ import annotations

import copy
import json

import pytest

from validator import (
    canonical_sha256,
    load_registry,
    validate_artifact,
    validate_config_snapshot,
    validate_event,
    validate_manifest,
)
from validator.__main__ import detect, main
from validator.registry import CONTRACTS_DIR

RUNTIME_DIR = CONTRACTS_DIR / "domain_packs" / "hr" / "examples" / "runtime"
RUNTIME_EXAMPLES = sorted(RUNTIME_DIR.glob("*.json"))


def _load(name: str):
    return json.loads((RUNTIME_DIR / name).read_text(encoding="utf-8"))


def _rules(issues):
    return {i.rule for i in issues}


@pytest.fixture(scope="module")
def registry():
    return load_registry()


@pytest.fixture
def artifact():
    return _load("artifact_rendered_email.json")


@pytest.fixture
def manifest():
    return _load("manifest_send_invite.json")


@pytest.fixture
def snapshot():
    return _load("config_snapshot_backend_run.json")


def _reseal_manifest(doc: dict) -> dict:
    doc = copy.deepcopy(doc)
    body = {k: v for k, v in doc.items() if k != "manifest_hash"}
    doc["manifest_hash"] = canonical_sha256(body)
    return doc


@pytest.mark.parametrize("path", RUNTIME_EXAMPLES, ids=lambda p: p.name)
def test_runtime_examples_pass_cli_autodetect(path, registry):
    doc = json.loads(path.read_text(encoding="utf-8"))
    kind, check = detect(doc)
    assert kind != "graph", f"{path.name} không được nhận diện nhầm là graph"
    issues = check(doc, registry)
    assert issues == [], "\n".join(map(str, issues))


def test_cli_runs_on_all_runtime_examples():
    assert main([str(p) for p in RUNTIME_EXAMPLES]) == 0


# --------------------------------------------------------------------------- artifact (QS-02 / TOCTOU)


def test_artifact_schema_error(artifact, registry):
    del artifact["version"]
    assert _rules(validate_artifact(artifact, registry)) == {"M01"}


def test_artifact_toctou_tampering_detected(artifact, registry):
    """QS-02: sửa người nhận mà giữ nguyên content_hash phải bị chặn."""
    artifact["content"]["to"] = ["attacker@evil.example"]
    assert _rules(validate_artifact(artifact, registry)) == {"M02"}


def test_artifact_content_must_match_registered_type(artifact, registry):
    artifact["content"] = {"to": ["not-an-email"], "subject": "Hi", "body": "Body"}
    artifact["content_hash"] = canonical_sha256(artifact["content"])
    assert _rules(validate_artifact(artifact, registry)) == {"M02"}


def test_artifact_unknown_type(artifact, registry):
    artifact["artifact_type"] = "RenderedSms"
    assert _rules(validate_artifact(artifact, registry)) == {"M02"}


def test_canonical_sha256_normalizes_key_order_and_unicode_nfc():
    # 'ệ' tổ hợp (NFD) và dựng sẵn (NFC) phải cho cùng một hash
    nfc = {"b": 1, "a": "Tuy\u1ec3n d\u1ee5ng"}
    nfd = {"a": "Tuye\u0302\u0309n du\u0323ng", "b": 1}
    assert canonical_sha256(nfc) == canonical_sha256(nfd)


# --------------------------------------------------------------------------- approval manifest


def test_manifest_schema_error(manifest, registry):
    manifest["approver_ids"] = []
    assert _rules(validate_manifest(manifest, registry)) == {"M01"}


def test_manifest_tampering_detected(manifest, registry):
    manifest["connector_id"] = "con_other_mailbox"
    assert _rules(validate_manifest(manifest, registry)) == {"M02"}


def test_manifest_expiry_must_follow_approval_time(manifest, registry):
    manifest["expires_at"] = "2026-12-24T08:00:00Z"
    manifest = _reseal_manifest(manifest)
    assert _rules(validate_manifest(manifest, registry)) == {"M02"}


def test_manifest_requires_connector_for_external_provider_capability(manifest, registry):
    manifest["connector_id"] = None
    manifest = _reseal_manifest(manifest)
    assert _rules(validate_manifest(manifest, registry)) == {"M03"}


def test_manifest_rejects_decision_policy(manifest, registry):
    """Manifest mở khóa thao tác gửi ra ngoài chỉ được gắn với policy purpose=content."""
    manifest["approval_policy"] = {"id": "ap_hm_decides", "version": 1}
    manifest = _reseal_manifest(manifest)
    assert _rules(validate_manifest(manifest, registry)) == {"M03"}


def test_manifest_rejects_read_only_capability(manifest, registry):
    manifest["capability"] = "calendar.freebusy"
    manifest = _reseal_manifest(manifest)
    assert _rules(validate_manifest(manifest, registry)) == {"M03"}


# --------------------------------------------------------------------------- config snapshot


def test_config_snapshot_schema_error(snapshot, registry):
    snapshot["resolved_hash"] = "not_a_sha256"
    assert _rules(validate_config_snapshot(snapshot, registry)) == {"C01"}


def test_config_snapshot_validates_job_context(snapshot, registry):
    del snapshot["job_context"]["open_levels"]
    assert _rules(validate_config_snapshot(snapshot, registry)) == {"C02"}


def test_config_snapshot_checks_policy_id_prefixes(snapshot, registry):
    snapshot["approval_policies"]["shortlist_review"]["id"] = "sp_backend_developer"
    assert _rules(validate_config_snapshot(snapshot, registry)) == {"C02"}


# --------------------------------------------------------------------------- outbox events


def test_every_phase0_event_type_is_covered():
    covered = {_load(p.name)["event_type"] for p in RUNTIME_EXAMPLES if p.name.startswith("event_")}
    assert covered == {"workflow.published", "run.created", "checkpoint.created", "operation.unknown"}


def test_unknown_event_type_rejected(registry):
    evt = _load("event_run_created.json")
    evt["event_type"] = "invoice.paid"
    assert _rules(validate_event(evt, registry)) == {"E01"}


def test_event_payload_strict_no_extra_fields(registry):
    evt = _load("event_workflow_published.json")
    evt["payload"]["candidate_email"] = "pii@example.com"
    assert _rules(validate_event(evt, registry)) == {"E01"}


def test_operation_unknown_rejects_stateless_capability(registry):
    evt = _load("event_operation_unknown.json")
    evt["payload"]["capability"] = "calendar.freebusy"
    assert _rules(validate_event(evt, registry)) == {"E02"}


def test_content_checkpoint_requires_artifact_ref(registry):
    evt = _load("event_checkpoint_created.json")
    evt["payload"]["artifact"] = None
    assert _rules(validate_event(evt, registry)) == {"E02"}
