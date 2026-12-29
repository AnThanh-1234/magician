"""Unit tests Phase 1: PiiGuard (0-PII), AiGateway (Budget/Cache), WorkflowCompiler (Self-Repair/Coverage/What-If)."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from app.ai_compiler import (
    AiGateway,
    BudgetExceededError,
    ExecutionBudget,
    FakeLlmClient,
    PiiLeakError,
    WorkflowCompiler,
    assert_zero_pii,
    scan_pii,
)
from ports.llm import LlmRequest, LlmResponse, TokenUsage

REPO_ROOT = Path(__file__).resolve().parents[2]
LITE_EXAMPLE = json.loads(
    (REPO_ROOT / "contracts/domain_packs/order_inbox/examples/poultry_order_lite.v1_7.json").read_text(encoding="utf-8")
)


# ---------------------------------------------------------------------------
# 1. PiiGuard (QS-09: 0 PII ra LLM)
# ---------------------------------------------------------------------------


def test_pii_guard_blocks_email_vn_phone_and_cccd() -> None:
    assert [f.kind for f in scan_pii("Liên hệ nguyenvana@gmail.com")] == ["email"]
    assert [f.kind for f in scan_pii("Gọi SĐT 0912 345 678 hoặc +84987654321")] == ["vn_phone", "vn_phone"]
    assert [f.kind for f in scan_pii("CCCD: 079099012345")] == ["vn_national_id"]

    with pytest.raises(PiiLeakError) as exc:
        assert_zero_pii("Ứng viên có email test@company.vn")
    # Đảm bảo thông báo lỗi không lặp lại nguyên văn PII
    assert "test@company.vn" not in str(exc.value)


def test_pii_guard_allows_redacted_placeholders_and_normal_text() -> None:
    safe_text = "Ứng viên [[NAME_1]], liên hệ [[PHONE_1]] / [[EMAIL_1]], có 5 năm kinh nghiệm Python."
    assert scan_pii(safe_text) == []
    assert_zero_pii(safe_text)


# ---------------------------------------------------------------------------
# 2. AiGateway (0-PII + Cache + Budget + Model Pinning)
# ---------------------------------------------------------------------------


def test_ai_gateway_blocks_pii_before_calling_client() -> None:
    fake = FakeLlmClient(lambda req, idx: LlmResponse(content="{}", parsed_json={}))
    gw = AiGateway(fake)
    req = LlmRequest(model_id="claude-haiku-5-5", system_prompt="sys", user_prompt="SĐT khách là 0909123456")
    with pytest.raises(PiiLeakError):
        gw.complete(req)
    assert len(fake.calls) == 0


def test_ai_gateway_caches_by_input_hash_and_enforces_budget() -> None:
    fake = FakeLlmClient(
        lambda req, idx: LlmResponse(
            content='{"ok": true}',
            parsed_json={"ok": True},
            usage=TokenUsage(input_tokens=500, output_tokens=100),
            model_id=req.model_id,
        )
    )
    budget = ExecutionBudget(max_total_tokens=700, max_cost_usd=1.0)
    gw = AiGateway(fake, budget=budget)

    req1 = LlmRequest(model_id="claude-haiku-5-5", system_prompt="sys", user_prompt="Tóm tắt đơn hàng [[NAME_1]]")
    r1 = gw.complete(req1)
    r2 = gw.complete(req1)  # Trùng input_hash -> lấy từ cache, không tốn thêm token
    assert r1.from_cache is False
    assert r2.from_cache is True
    assert len(fake.calls) == 1
    assert budget.used_tokens == 600

    # Gọi prompt mới vượt quá trần 700 tokens sau khi đã dùng 600 -> vẫn cho qua lần 2 nhưng lần 3 phải chặn
    req2 = LlmRequest(model_id="claude-haiku-5-5", system_prompt="sys", user_prompt="Phân loại đơn số 2")
    gw.complete(req2)
    assert budget.used_tokens == 1200

    req3 = LlmRequest(model_id="claude-haiku-5-5", system_prompt="sys", user_prompt="Phân loại đơn số 3")
    with pytest.raises(BudgetExceededError):
        gw.complete(req3)


def test_ai_gateway_rejects_unpinned_model() -> None:
    fake = FakeLlmClient(lambda req, idx: LlmResponse(content="{}"))
    gw = AiGateway(fake)
    with pytest.raises(ValueError, match="không nằm trong danh sách cho phép"):
        gw.complete(LlmRequest(model_id="gpt-4o-mini", system_prompt="sys", user_prompt="hello"))


# ---------------------------------------------------------------------------
# 3. WorkflowCompiler (Self-Repair <= 2 + SOP Coverage 100% + What-If Nhịp 1)
# ---------------------------------------------------------------------------


def test_compiler_self_repairs_v09_error_and_generates_what_if_suggestions() -> None:
    # Lần 1: cố tình trả Graph Lite thiếu `notify_undo_node` trên `record_sheet` -> vi phạm V09
    broken_lite = copy.deepcopy(LITE_EXAMPLE)
    for node in broken_lite["nodes"]:
        if node["id"] == "record_sheet":
            node.pop("notify_undo_node", None)

    clauses = [
        "Đọc tin nhắn đặt hàng thịt gà từ khách",
        "Ghi vào Google Sheet và đặt lịch giao",
    ]
    coverage_full = [
        {"clause": clauses[0], "status": "applied", "mapped_to": "extract_order"},
        {"clause": clauses[1], "status": "applied", "mapped_to": "record_sheet,schedule_prep"},
    ]

    def handler(req: LlmRequest, idx: int) -> LlmResponse:
        stage = req.metadata.get("stage", "")
        if stage == "compile":
            return LlmResponse(
                content="",
                parsed_json={"graph_ir": broken_lite, "coverage_report": coverage_full},
                usage=TokenUsage(input_tokens=1000, output_tokens=500),
            )
        if stage == "repair_1":
            # Xác nhận Compiler đã gửi đúng lỗi V09 cho LLM sửa
            assert '"rule": "V09"' in req.user_prompt
            return LlmResponse(
                content="",
                parsed_json={"graph_ir": LITE_EXAMPLE, "coverage_report": coverage_full},
                usage=TokenUsage(input_tokens=1200, output_tokens=500),
            )
        assert stage == "proactive_what_if"
        return LlmResponse(
            content="",
            parsed_json={
                "suggestions": [
                    {
                        "scenario": "Khách đặt sau 18h đòi giao sáng hôm sau",
                        "why_it_matters": "Không kịp chuẩn bị hàng nếu không có giờ cắt đơn",
                        "quick_choices": ["Hỏi chủ duyệt", "Tự hẹn sang chiều hôm sau"],
                        "target_rule_slot": "order_exception_gate",
                    }
                ]
            },
            usage=TokenUsage(input_tokens=300, output_tokens=150),
        )

    compiler = WorkflowCompiler(AiGateway(FakeLlmClient(handler)))
    result = compiler.compile("\n".join(clauses), execution_profile="lite", pack="order_inbox")

    assert result.issues == []
    assert result.repair_attempts == 1
    assert result.readiness == "green"
    assert len(result.coverage_report) == 2
    assert len(result.edge_case_suggestions) == 1
    assert result.edge_case_suggestions[0].target_rule_slot == "order_exception_gate"


def test_compiler_catches_missing_sop_clause_and_returns_yellow_on_ambiguous() -> None:
    clauses = ["Lọc CV ứng viên", "Ưu tiên người gần công ty"]

    def handler(req: LlmRequest, idx: int) -> LlmResponse:
        stage = req.metadata.get("stage", "")
        if stage == "compile":
            # Lần 1 bỏ sót câu 2 -> phải bị COV01 bắt buộc sửa
            return LlmResponse(
                content="",
                parsed_json={
                    "graph_ir": LITE_EXAMPLE,
                    "coverage_report": [{"clause": clauses[0], "status": "applied", "mapped_to": "extract_order"}],
                },
            )
        # Lần 2 đánh dấu câu 2 là ambiguous (mơ hồ) -> hết lỗi nhưng readiness = yellow
        return LlmResponse(
            content="",
            parsed_json={
                "graph_ir": LITE_EXAMPLE,
                "coverage_report": [
                    {"clause": clauses[0], "status": "applied", "mapped_to": "extract_order"},
                    {
                        "clause": clauses[1],
                        "status": "ambiguous",
                        "clarifying_question": "Khoảng cách tối đa bao nhiêu km được coi là gần?",
                    },
                ],
            },
        )

    compiler = WorkflowCompiler(AiGateway(FakeLlmClient(handler)))
    result = compiler.compile("\n".join(clauses), execution_profile="lite", pack="order_inbox", include_what_if=False)

    assert result.issues == []
    assert result.repair_attempts == 1
    assert result.readiness == "yellow"


def test_compiler_returns_red_when_unfixable_after_max_repairs() -> None:
    broken_lite = copy.deepcopy(LITE_EXAMPLE)
    for node in broken_lite["nodes"]:
        if node["id"] == "record_sheet":
            node.pop("notify_undo_node", None)

    fake = FakeLlmClient(
        lambda req, idx: LlmResponse(
            content="",
            parsed_json={
                "graph_ir": broken_lite,
                "coverage_report": [{"clause": "Nhận đơn gà", "status": "applied"}],
            },
        )
    )
    compiler = WorkflowCompiler(AiGateway(fake), max_repair_attempts=2)
    result = compiler.compile("Nhận đơn gà", execution_profile="lite", pack="order_inbox")

    assert result.readiness == "red"
    assert result.repair_attempts == 2
    assert len(fake.calls) == 3  # 1 lần compile + 2 lần tự sửa
    assert any(i.rule == "V09" for i in result.issues)
    assert result.edge_case_suggestions == []
