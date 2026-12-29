"""Kiểm tra các contract runtime của Phase 0: Artifact, Approval Manifest, Config Snapshot và Outbox Events.

| Luật | Nội dung |
| M01 | Artifact / Approval Manifest hợp lệ JSON Schema |
| M02 | Toàn vẹn nội dung: kiểu artifact tồn tại và khớp schema; canonical SHA-256 (Unicode NFC) khớp hash; expires_at > approved_at |
| M03 | Ngữ nghĩa Manifest: capability tồn tại, đúng version, không dùng cho side_effect=none, có connector_id khi cần,
|     | policy duyệt là content |
| C01 | Run Config Snapshot hợp lệ JSON Schema |
| C02 | job_context khớp kiểu JobContext của pack; policy tham chiếu (nếu thuộc pack) đúng loại |
| E01 | Outbox Event hợp lệ envelope và schema riêng của event_type đã đăng ký |
| E02 | Ràng buộc ngữ nghĩa của sự kiện (vd. operation.unknown chỉ dùng cho capability qua ledger; checkpoint content có artifact) |
| B01 | Cấu hình Enterprise BYOK LLM hợp lệ schema (chỉ gói enterprise, khóa đã che masked_hint, mã hóa AES-256-GCM) |
| B02 | Endpoint BYOK hợp lệ: azure_openai / openai_compatible_local bắt buộc có base_url; Cloud bắt buộc HTTPS |
| B03 | Trạng thái xác thực BYOK nhất quán: verified đòi hỏi verified_at khác null và structured_output_check_passed = true |
"""

from __future__ import annotations

import hashlib
import json
import unicodedata
from datetime import datetime
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry as RefRegistry
from referencing import Resource
from referencing.jsonschema import DRAFT202012

from .registry import Registry, default_registry
from .validate import Issue, _json_path

_FORMAT_CHECKER = FormatChecker()


def _type_registry(reg: Registry) -> RefRegistry:
    return RefRegistry().with_resources(
        [(f"types/{name}.json", Resource.from_contents(doc, default_specification=DRAFT202012)) for name, doc in reg.types.items()]
    )


def canonical_json(payload: Any) -> str:
    """Chuỗi JSON chuẩn hóa (sắp xếp key, không khoảng trắng thừa, Unicode NFC — SAD 7.3)."""
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return unicodedata.normalize("NFC", raw)


def canonical_sha256(payload: Any) -> str:
    """Tính `sha256:<hex>` trên chuỗi JSON chuẩn hóa (SAD 7.3)."""
    digest = hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()
    return f"sha256:{digest}"


def schema_issues_with_format(validator: Draft202012Validator, doc: Any, rule: str, prefix: str = "") -> list[Issue]:
    checked = Draft202012Validator(validator.schema, registry=validator._registry, format_checker=_FORMAT_CHECKER)
    errors = sorted(checked.iter_errors(doc), key=lambda e: [str(p) for p in e.absolute_path])
    issues = []
    for e in errors:
        rel = _json_path(e.absolute_path) if list(e.absolute_path) else ""
        path = (prefix + rel) or "/"
        issues.append(Issue(rule, e.message, None, path))
    return issues


def _parse_iso(ts: str) -> datetime | None:
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None


# --------------------------------------------------------------------------- artifact & manifest


def validate_artifact(doc: Any, registry: Registry | None = None) -> list[Issue]:
    reg = registry or default_registry()
    issues = schema_issues_with_format(reg.validators["artifact"], doc, "M01")
    if issues:
        return issues

    type_name = doc["artifact_type"]
    type_schema = reg.types.get(type_name)
    if type_schema is None:
        issues.append(Issue("M02", f"kiểu artifact '{type_name}' không có trong registry", None, "/artifact_type"))
    else:
        type_validator = Draft202012Validator(type_schema, registry=_type_registry(reg), format_checker=_FORMAT_CHECKER)
        issues += schema_issues_with_format(type_validator, doc["content"], "M02", prefix="/content")

    expected_hash = canonical_sha256(doc["content"])
    if doc["content_hash"] != expected_hash:
        msg = f"content_hash không khớp canonical SHA-256 của content (mong đợi {expected_hash})"
        issues.append(Issue("M02", msg, None, "/content_hash"))
    return issues


def validate_manifest(doc: Any, registry: Registry | None = None) -> list[Issue]:
    reg = registry or default_registry()
    issues = schema_issues_with_format(reg.validators["manifest"], doc, "M01")
    if issues:
        return issues

    body = {k: v for k, v in doc.items() if k != "manifest_hash"}
    expected_hash = canonical_sha256(body)
    if doc["manifest_hash"] != expected_hash:
        msg = f"manifest_hash không khớp canonical SHA-256 của manifest (mong đợi {expected_hash})"
        issues.append(Issue("M02", msg, None, "/manifest_hash"))

    approved_dt = _parse_iso(doc["approved_at"])
    expires_dt = _parse_iso(doc["expires_at"])
    if approved_dt is not None and expires_dt is not None and expires_dt <= approved_dt:
        issues.append(Issue("M02", "expires_at phải lớn hơn approved_at", None, "/expires_at"))

    cap = reg.capabilities.get(doc["capability"])
    if cap is None:
        issues.append(Issue("M03", f"capability '{doc['capability']}' không có trong registry", None, "/capability"))
    else:
        if cap.version != doc["capability_version"]:
            msg = f"'{cap.name}' có version {cap.version}, manifest ghi {doc['capability_version']}"
            issues.append(Issue("M03", msg, None, "/capability_version"))
        if cap.side_effect == "none":
            issues.append(Issue("M03", f"capability '{cap.name}' có side_effect=none, không dùng Approval Manifest", None, "/capability"))
        if cap.connector_provider and doc["connector_id"] is None:
            msg = f"capability '{cap.name}' cần kết nối '{cap.connector_provider}', connector_id không được null"
            issues.append(Issue("M03", msg, None, "/connector_id"))

    pol_ref = doc["approval_policy"]
    pol = reg.approval_policies.get((pol_ref["id"], pol_ref["version"]))
    if pol is not None and pol["purpose"] != "content":
        msg = f"Approval Manifest chỉ sinh từ policy purpose=content ('{pol_ref['id']}' là {pol['purpose']})"
        issues.append(Issue("M03", msg, None, "/approval_policy"))
    return issues


# --------------------------------------------------------------------------- config snapshot


def validate_config_snapshot(doc: Any, registry: Registry | None = None) -> list[Issue]:
    reg = registry or default_registry()
    issues = schema_issues_with_format(reg.validators["config_snapshot"], doc, "C01")
    if issues:
        return issues

    if "job_context" in doc and "job" in reg.context_scopes:
        job_type = reg.types[reg.context_scopes["job"]]
        job_validator = Draft202012Validator(job_type, registry=_type_registry(reg), format_checker=_FORMAT_CHECKER)
        issues += schema_issues_with_format(job_validator, doc["job_context"], "C02", prefix="/job_context")

    sp = doc.get("scoring_policy")
    if sp is not None and not sp["id"].startswith("sp_"):
        issues.append(Issue("C02", f"scoring_policy.id phải bắt đầu bằng 'sp_' (đang là '{sp['id']}')", None, "/scoring_policy/id"))

    for slot, ap in doc["approval_policies"].items():
        if not ap["id"].startswith("ap_"):
            msg = f"approval policy cho slot '{slot}' phải có id bắt đầu bằng 'ap_' (đang là '{ap['id']}')"
            issues.append(Issue("C02", msg, None, f"/approval_policies/{slot}/id"))
    return issues


# --------------------------------------------------------------------------- outbox events


def validate_event(doc: Any, registry: Registry | None = None) -> list[Issue]:
    reg = registry or default_registry()
    issues = schema_issues_with_format(reg.validators["event_envelope"], doc, "E01")
    if issues:
        return issues

    event_type = doc["event_type"]
    key = f"event:{event_type}"
    if key not in reg.validators:
        known = sorted(k[len("event:") :] for k in reg.validators if k.startswith("event:"))
        return [Issue("E01", f"event_type '{event_type}' chưa có schema đăng ký (có: {known})", None, "/event_type")]

    issues = schema_issues_with_format(reg.validators[key], doc, "E01")
    if issues:
        return issues

    payload = doc["payload"]
    if event_type == "operation.unknown":
        cap = reg.capabilities.get(payload["capability"])
        if cap is None:
            issues.append(Issue("E02", f"capability '{payload['capability']}' không có trong registry", None, "/payload/capability"))
        elif cap.side_effect == "none":
            msg = f"capability '{cap.name}' có side_effect=none nên không đi qua ledger và không thể ở trạng thái UNKNOWN"
            issues.append(Issue("E02", msg, None, "/payload/capability"))
    elif event_type == "checkpoint.created":
        if payload["purpose"] == "content" and payload.get("artifact") is None:
            issues.append(Issue("E02", "checkpoint purpose=content bắt buộc đính kèm tham chiếu artifact", None, "/payload/artifact"))
        if payload["purpose"] == "decision" and payload.get("artifact") is not None:
            issues.append(Issue("E02", "checkpoint purpose=decision không đính kèm artifact nội dung", None, "/payload/artifact"))
    return issues


def is_artifact(doc: Any) -> bool:
    return isinstance(doc, dict) and "artifact_id" in doc and "artifact_type" in doc and "content_hash" in doc


def is_manifest(doc: Any) -> bool:
    return isinstance(doc, dict) and "manifest_id" in doc and "manifest_hash" in doc


def is_config_snapshot(doc: Any) -> bool:
    return isinstance(doc, dict) and "workflow_version_id" in doc and "resolved_hash" in doc and "approval_policies" in doc


def is_event(doc: Any) -> bool:
    return isinstance(doc, dict) and "event_id" in doc and "event_type" in doc and "aggregate_type" in doc


# --------------------------------------------------------------------------- enterprise BYOK config


def validate_byok_config(doc: Any, registry: Registry | None = None) -> list[Issue]:
    reg = registry or default_registry()
    issues = schema_issues_with_format(reg.validators["byok_config"], doc, "B01")
    if issues:
        return issues

    provider = doc["provider"]
    base_url = doc["base_url"]
    if provider in ("azure_openai", "openai_compatible_local") and base_url is None:
        msg = f"provider '{provider}' bắt buộc khai báo base_url (endpoint riêng hoặc vLLM nội bộ)"
        issues.append(Issue("B02", msg, None, "/base_url"))
    if base_url is not None and doc["deployment_mode"] != "self_hosted_docker" and not base_url.startswith("https://"):
        msg = "base_url trên môi trường Cloud / Dedicated VPC bắt buộc dùng giao thức https://"
        issues.append(Issue("B02", msg, None, "/base_url"))

    ver = doc["verification"]
    if ver["status"] == "verified":
        if ver["verified_at"] is None:
            issues.append(Issue("B03", "BYOK ở trạng thái verified phải có thời điểm verified_at", None, "/verification/verified_at"))
        if not ver["structured_output_check_passed"]:
            msg = "BYOK chỉ được đánh dấu verified khi bài kiểm tra Structured Outputs đã vượt qua"
            issues.append(Issue("B03", msg, None, "/verification/structured_output_check_passed"))
    return issues


def is_byok_config(doc: Any) -> bool:
    return isinstance(doc, dict) and str(doc.get("config_id", "")).startswith("llmcfg_") and "role_bindings" in doc
