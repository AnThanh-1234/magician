"""AI Compiler (Phase 1): biên dịch Prompt/SOP -> Graph IR + Báo cáo độ phủ 100% + Self-Repair (<= 2) + What-If Nhịp 1."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Literal

from ports.llm import LlmRequest
from validator.registry import Registry, default_registry
from validator.validate import Issue, validate_graph

from .ai_gateway import AiGateway

ReadinessLevel = Literal["green", "yellow", "red"]
CoverageStatus = Literal["applied", "ambiguous", "unsupported"]

COMPILER_MODEL_ID = "claude-opus-5-5"
WHAT_IF_MODEL_ID = "claude-haiku-5-5"


@dataclass(frozen=True)
class CoverageItem:
    clause: str
    status: CoverageStatus
    mapped_to: str | None = None
    clarifying_question: str | None = None


@dataclass(frozen=True)
class EdgeCaseSuggestion:
    scenario: str
    why_it_matters: str
    quick_choices: list[str]
    target_rule_slot: str | None = None


@dataclass(frozen=True)
class CompileResult:
    graph_ir: dict[str, Any]
    issues: list[Issue]
    coverage_report: list[CoverageItem]
    readiness: ReadinessLevel
    repair_attempts: int
    edge_case_suggestions: list[EdgeCaseSuggestion] = field(default_factory=list)


def split_sop_clauses(prompt_or_sop: str) -> list[str]:
    """Tách văn bản SOP/Prompt thành các câu/ý nghiệp vụ không rỗng để đối chiếu độ phủ 100%."""
    raw_parts = re.split(r"[\n;]+", prompt_or_sop)
    clauses: list[str] = []
    for part in raw_parts:
        cleaned = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", part).strip()
        if cleaned:
            clauses.append(cleaned)
    return clauses


def verify_sop_coverage(clauses: list[str], report: list[CoverageItem]) -> list[str]:
    """Bất biến Compiler: không có câu nghiệp vụ nào bị bỏ sót âm thầm khỏi coverage_report."""
    covered = {item.clause.strip().lower() for item in report}
    return [c for c in clauses if c.strip().lower() not in covered]


class WorkflowCompiler:
    """Biên dịch Prompt/SOP -> Graph IR hợp lệ 45 luật tĩnh kèm vòng tự sửa tối đa `max_repair_attempts`."""

    def __init__(
        self,
        gateway: AiGateway,
        *,
        registry: Registry | None = None,
        max_repair_attempts: int = 2,
    ) -> None:
        self.gateway = gateway
        self.registry = registry or default_registry()
        self.max_repair_attempts = max_repair_attempts

    def compile(
        self,
        prompt_or_sop: str,
        *,
        execution_profile: Literal["lite", "enterprise"] = "lite",
        pack: str = "order_inbox",
        include_what_if: bool = True,
    ) -> CompileResult:
        clauses = split_sop_clauses(prompt_or_sop)
        system_prompt = (
            "Bạn là AI Compiler biên dịch mô tả nghiệp vụ tiếng Việt thành Graph IR v1.6 JSON hợp lệ "
            f"(execution_profile='{execution_profile}', pack='{pack}') kèm coverage_report đủ 100% câu đầu vào."
        )
        user_prompt = json.dumps(
            {
                "execution_profile": execution_profile,
                "pack": pack,
                "clauses": clauses,
                "raw_input": prompt_or_sop,
            },
            ensure_ascii=False,
        )

        graph_ir: dict[str, Any] = {}
        coverage: list[CoverageItem] = []
        issues: list[Issue] = []
        repair_attempts = 0

        for attempt in range(self.max_repair_attempts + 1):
            req = LlmRequest(
                model_id=COMPILER_MODEL_ID,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                json_schema={"type": "object", "required": ["graph_ir", "coverage_report"]},
                metadata={"stage": "compile" if attempt == 0 else f"repair_{attempt}"},
            )
            resp = self.gateway.complete(req, use_cache=(attempt == 0))
            payload = resp.parsed_json if resp.parsed_json is not None else json.loads(resp.content)
            graph_ir = payload.get("graph_ir", {})
            coverage = [
                CoverageItem(
                    clause=item["clause"],
                    status=item["status"],
                    mapped_to=item.get("mapped_to"),
                    clarifying_question=item.get("clarifying_question"),
                )
                for item in payload.get("coverage_report", [])
            ]

            issues = validate_graph(graph_ir, self.registry)
            missing_clauses = verify_sop_coverage(clauses, coverage)
            for mc in missing_clauses:
                issues.append(Issue("COV01", f"Câu SOP bị bỏ sót khỏi coverage_report: '{mc}'", None, "/coverage_report"))

            if not issues:
                break
            if attempt < self.max_repair_attempts:
                repair_attempts += 1
                user_prompt = json.dumps(
                    {
                        "instruction": "Sửa toàn bộ lỗi Static Validator & SOP Coverage bên dưới và trả lại JSON đầy đủ.",
                        "previous_graph_ir": graph_ir,
                        "validator_issues": [i.to_dict() for i in issues],
                        "clauses": clauses,
                    },
                    ensure_ascii=False,
                )

        readiness = self._compute_readiness(issues, coverage)
        suggestions: list[EdgeCaseSuggestion] = []
        if include_what_if and not issues:
            suggestions = self.generate_what_if_suggestions(prompt_or_sop, graph_ir, execution_profile=execution_profile)

        return CompileResult(
            graph_ir=graph_ir,
            issues=issues,
            coverage_report=coverage,
            readiness=readiness,
            repair_attempts=repair_attempts,
            edge_case_suggestions=suggestions,
        )

    def generate_what_if_suggestions(
        self,
        prompt_or_sop: str,
        graph_ir: dict[str, Any],
        *,
        execution_profile: Literal["lite", "enterprise"] = "lite",
    ) -> list[EdgeCaseSuggestion]:
        """Nhịp 1 (Pre-flight What-If): chạy ngầm gợi ý 3–5 tình huống đặc biệt không chặn luồng chính."""
        rule_slots = [n["rule_slot"] for n in graph_ir.get("nodes", []) if isinstance(n, dict) and n.get("rule_slot")]
        req = LlmRequest(
            model_id=WHAT_IF_MODEL_ID,
            system_prompt=(
                "Bạn là chuyên gia phân tích rủi ro vận hành. Hãy đề xuất 3-5 tình huống đặc biệt dễ xảy ra "
                "trong thực tế kèm 2-3 lựa chọn xử lý 1 chạm cho người dùng (không bắt trả lời ngay)."
            ),
            user_prompt=json.dumps(
                {
                    "execution_profile": execution_profile,
                    "prompt": prompt_or_sop,
                    "available_rule_slots": rule_slots,
                },
                ensure_ascii=False,
            ),
            json_schema={"type": "object", "required": ["suggestions"]},
            metadata={"stage": "proactive_what_if"},
        )
        resp = self.gateway.complete(req, use_cache=True)
        payload = resp.parsed_json if resp.parsed_json is not None else json.loads(resp.content)
        return [
            EdgeCaseSuggestion(
                scenario=s["scenario"],
                why_it_matters=s["why_it_matters"],
                quick_choices=list(s["quick_choices"]),
                target_rule_slot=s.get("target_rule_slot"),
            )
            for s in payload.get("suggestions", [])
        ]

    @staticmethod
    def _compute_readiness(issues: list[Issue], coverage: list[CoverageItem]) -> ReadinessLevel:
        if issues:
            return "red"
        if any(item.status in ("ambiguous", "unsupported") for item in coverage):
            return "yellow"
        return "green"
