"""Sinh bộ ví dụ sai (contracts/domain_packs/hr/examples/invalid/) từ graph mẫu hợp lệ.

Mỗi ví dụ = graph mẫu + đúng một lỗi, cài theo id node (không theo vị trí), nên khi graph mẫu đổi
chỉ cần chạy lại: python tools/gen_invalid_examples.py
"""

from __future__ import annotations

import copy
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

HR = Path(__file__).resolve().parents[2] / "contracts" / "domain_packs" / "hr" / "examples"
BASE = HR / "hr_screening.v1_6.json"
OUT = HR / "invalid"

Graph = dict[str, Any]


def node(g: Graph, nid: str) -> dict[str, Any]:
    return next(n for n in g["nodes"] if n["id"] == nid)


def edge(g: Graph, src: str, when: str) -> dict[str, Any]:
    return next(e for e in g["edges"] if e["from"] == src and e.get("when") == when)


def _set(nid: str, path: list[str], value: Any) -> Callable[[Graph], None]:
    def mutate(g: Graph) -> None:
        target = node(g, nid)
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] = value

    return mutate


def _delete(nid: str, key: str) -> Callable[[Graph], None]:
    return lambda g: node(g, nid).pop(key)


def _add_edge(src: str, dst: str, when: str | None = None) -> Callable[[Graph], None]:
    e = {"from": src, "to": dst} | ({"when": when} if when else {})
    return lambda g: g["edges"].append(e)


def _duplicate_node(g: Graph) -> None:
    g["nodes"].append(copy.deepcopy(node(g, "log_rejected")))


def _escape_body(g: Graph) -> None:
    outside = copy.deepcopy(node(g, "log_rejected")) | {"id": "notify_outside"}
    g["nodes"].append(outside)
    g["edges"].append({"from": "send_email", "to": "notify_outside"})


def _drop_hold_case(g: Graph) -> None:
    g["edges"].remove(edge(g, "route_candidate", "case:hold"))


def _sensitive_input(g: Graph) -> None:
    g["inputs_schema"]["properties"]["max_age"] = {"type": "integer"}


CASES: dict[str, tuple[str, str, Callable[[Graph], None]]] = {
    "v01_bad_on_error.json": ("V01", "on_error không thuộc tập giá trị cho phép", _set("send_email", ["on_error"], "retry_forever")),
    "v01_unknown_property.json": (
        "V01",
        "Node có thuộc tính ngoài schema (temperature đã bị bỏ ở ADR-008)",
        _set("parse_cv", ["temperature"], 0),
    ),
    "v02_duplicate_id.json": ("V02", "Hai node trùng id", _duplicate_node),
    "v02_duplicate_policy_slot.json": (
        "V02",
        "Hai điểm duyệt dùng chung policy_slot",
        _set("hr_approve_email", ["policy_slot"], "shortlist_review"),
    ),
    "v03_edge_to_missing_node.json": ("V03", "Edge trỏ tới node không tồn tại", _add_edge("draft_email", "notify_hm")),
    "v04_cycle.json": ("V04", "Chu trình trong body: send_email quay lại parse_cv", _add_edge("send_email", "parse_cv")),
    "v04_edge_escapes_body.json": ("V04", "Edge từ trong body ra node ngoài body", _escape_body),
    "v05_switch_missing_case.json": ("V05", "Switch không có nhánh cho route 'hold' và không có default", _drop_hold_case),
    "v05_switch_dead_case.json": (
        "V05",
        "Switch có nhánh case:archived không bao giờ xảy ra",
        _add_edge("route_candidate", "log_rejected", "case:archived"),
    ),
    "v05_approval_bad_branch.json": (
        "V05",
        "Nhánh ra từ human_approval dùng when=true",
        _add_edge("shortlist_review", "log_rejected", "true"),
    ),
    "v06_ref_bad_scope.json": (
        "V06",
        "Phạm vi ref sai chính tả (input thay vì inputs)",
        _set("draft_email", ["input_mapping", "job_title", "ref"], "input.job_title"),
    ),
    "v06_ref_not_ancestor.json": (
        "V06",
        "draft_email dùng output của send_email (chạy sau)",
        _set("draft_email", ["input_mapping", "highlights"], {"ref": "nodes.send_email.output.message_id", "type": "string"}),
    ),
    "v06_ref_not_dominator.json": (
        "V06",
        "mark_talent_pool (OR-join) dùng output của shortlist_review, node chỉ chạy trên nhánh timed_out",
        _set("mark_talent_pool", ["input_mapping", "reason_code"], {"ref": "nodes.shortlist_review.output.comment", "type": "string"}),
    ),
    "v06_unknown_field.json": (
        "V06",
        "Trường không tồn tại trong CvDocument (raw_text chứa PII)",
        _set("parse_cv", ["input_mapping", "cv_text", "ref"], "item.cv.raw_text"),
    ),
    "v06_unknown_job_field.json": (
        "V06",
        "Phạm vi job.* không có thông tin cá nhân của HM",
        _set("draft_email", ["input_mapping", "job_title", "ref"], "job.hiring_manager_name"),
    ),
    "v07_literal_not_in_enum.json": (
        "V07",
        "Giá trị status không thuộc enum của capability",
        _set("log_rejected", ["input_mapping", "status", "value"], "deleted"),
    ),
    "v07_type_mismatch.json": (
        "V07",
        "highlights là array nhưng khai báo string",
        _set("draft_email", ["input_mapping", "highlights", "type"], "string"),
    ),
    "v08_unknown_capability.json": ("V08", "Capability không có trong registry", _set("send_email", ["capability"], "sms.send")),
    "v08_unpinned_model.json": (
        "V08",
        "score_cv dùng model không nằm trong danh sách runtime đã chốt (ADR-008), ở đây là model của Compiler",
        _set("score_cv", ["model_policy", "model_id"], "claude-opus-5-5"),
    ),
    "v09_approval_scope_mismatch.json": (
        "V09",
        "approval_scope không khớp capability được gửi",
        _set("hr_approve_email", ["approval_scope"], "calendar.book"),
    ),
    "v09_bypass_approved_artifact.json": (
        "V09",
        "send_email lấy bản nháp thay vì bản đã duyệt (TOCTOU)",
        _set("send_email", ["input_mapping", "email", "ref"], "nodes.draft_email.output"),
    ),
    "v09_external_without_approval.json": (
        "V09",
        "Thao tác external không có requires_approval",
        _delete("send_email", "requires_approval"),
    ),
    "v09_decision_gates_external.json": (
        "V09",
        "Duyệt quyết định (HM chọn ứng viên) không thay được duyệt nội dung email",
        _set("send_email", ["requires_approval"], "shortlist_review"),
    ),
    "v10_missing_timeout.json": ("V10", "Node thực thi thiếu timeout_ms", _delete("parse_cv", "timeout_ms")),
    "v11_sensitive_input.json": ("V11", "Input của workflow là thuộc tính nhạy cảm", _sensitive_input),
    "v11_sensitive_ref.json": (
        "V11",
        "Dùng năm sinh của ứng viên khi soạn email",
        _set("draft_email", ["input_mapping", "age"], {"ref": "nodes.parse_cv.output.birth_year", "type": "integer"}),
    ),
}


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    base = json.loads(BASE.read_text(encoding="utf-8"))
    for old in OUT.glob("*.json"):
        old.unlink()
    expected = {}
    for name, (rule, description, mutate) in CASES.items():
        g = copy.deepcopy(base)
        mutate(g)
        (OUT / name).write_text(json.dumps(g, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        expected[name] = {"rule": rule, "description": description}
    (OUT / "expected.json").write_text(json.dumps(expected, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Đã sinh {len(CASES)} ví dụ sai vào {OUT}")


if __name__ == "__main__":
    main()
