"""Internal AI Gateway: chốt chặn 0-PII (QS-09), kiểm soát Execution Budget, cache theo `input_hash`."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from ports.llm import LlmClient, LlmRequest, LlmResponse, TokenUsage

from .pii_guard import assert_zero_pii

# Giá tham khảo (USD / 1M tokens) để chặn trần Execution Budget tại gateway
MODEL_PRICE_PER_1M: dict[str, tuple[float, float]] = {
    "claude-opus-5-5": (5.0, 25.0),
    "claude-haiku-5-5": (0.8, 4.0),
}


class BudgetExceededError(RuntimeError):
    """Ném ra khi vượt trần token hoặc chi phí của phiên biên dịch / WorkflowRun."""


@dataclass
class ExecutionBudget:
    max_total_tokens: int = 100_000
    max_cost_usd: float = 0.50
    used_tokens: int = 0
    used_cost_usd: float = 0.0

    def check_before_call(self, estimated_tokens: int = 0) -> None:
        if self.used_tokens + estimated_tokens > self.max_total_tokens:
            raise BudgetExceededError(f"Vượt trần token ({self.used_tokens + estimated_tokens} > {self.max_total_tokens})")
        if self.used_cost_usd >= self.max_cost_usd:
            raise BudgetExceededError(f"Vượt trần chi phí (${self.used_cost_usd:.4f} >= ${self.max_cost_usd:.4f})")

    def record(self, model_id: str, usage: TokenUsage) -> None:
        self.used_tokens += usage.total_tokens
        in_price, out_price = MODEL_PRICE_PER_1M.get(model_id, (5.0, 25.0))
        cost = (usage.input_tokens * in_price + usage.output_tokens * out_price) / 1_000_000
        self.used_cost_usd += cost


class AiGateway:
    """Cổng gọi LLM duy nhất trong toàn hệ thống (không bao giờ gọi trực tiếp SDK từ UseCase)."""

    def __init__(
        self,
        client: LlmClient,
        *,
        budget: ExecutionBudget | None = None,
        enforce_zero_pii: bool = True,
        allowed_models: set[str] | None = None,
    ) -> None:
        self._client = client
        self.budget = budget or ExecutionBudget()
        self.enforce_zero_pii = enforce_zero_pii
        self.allowed_models = allowed_models or set(MODEL_PRICE_PER_1M.keys())
        self._cache: dict[str, LlmResponse] = {}

    @staticmethod
    def input_hash(request: LlmRequest) -> str:
        payload = {
            "model_id": request.model_id,
            "system_prompt": request.system_prompt,
            "user_prompt": request.user_prompt,
            "json_schema": request.json_schema,
            "temperature": request.temperature,
        }
        raw = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def complete(self, request: LlmRequest, *, use_cache: bool = True) -> LlmResponse:
        if request.model_id not in self.allowed_models:
            raise ValueError(f"Model '{request.model_id}' không nằm trong danh sách cho phép {sorted(self.allowed_models)}")

        if self.enforce_zero_pii:
            assert_zero_pii(request.system_prompt, request.user_prompt)

        key = self.input_hash(request)
        if use_cache and key in self._cache:
            cached = self._cache[key]
            return LlmResponse(
                content=cached.content,
                parsed_json=cached.parsed_json,
                usage=TokenUsage(),
                model_id=cached.model_id,
                from_cache=True,
            )

        self.budget.check_before_call()
        response = self._client.complete(request)
        self.budget.record(request.model_id, response.usage)
        if use_cache:
            self._cache[key] = response
        return response


class FakeLlmClient:
    """Adapter giả lập chạy test 100% offline không cần API key."""

    def __init__(self, handler: Callable[[LlmRequest, int], LlmResponse]) -> None:
        self._handler = handler
        self.calls: list[LlmRequest] = []

    def complete(self, request: LlmRequest) -> LlmResponse:
        idx = len(self.calls)
        self.calls.append(request)
        return self._handler(request, idx)


@dataclass
class AnthropicLlmClient:
    """Adapter gọi Anthropic Messages API (lazy-import SDK để không rò rỉ phụ thuộc vào domain/test)."""

    api_key: str
    timeout_s: float = 30.0
    _client: Any = field(default=None, init=False, repr=False)

    def _get_sdk_client(self) -> Any:
        if self._client is None:
            import anthropic  # type: ignore[import-not-found]

            self._client = anthropic.Anthropic(api_key=self.api_key, timeout=self.timeout_s)
        return self._client

    def complete(self, request: LlmRequest) -> LlmResponse:
        sdk = self._get_sdk_client()
        kwargs: dict[str, Any] = {
            "model": request.model_id,
            "max_tokens": request.max_tokens,
            "temperature": request.temperature,
            "system": [{"type": "text", "text": request.system_prompt, "cache_control": {"type": "ephemeral"}}],
            "messages": [{"role": "user", "content": request.user_prompt}],
        }
        msg = sdk.messages.create(**kwargs)
        text_parts = [block.text for block in msg.content if getattr(block, "type", None) == "text"]
        content = "\n".join(text_parts)
        parsed = None
        if request.json_schema is not None:
            parsed = json.loads(content)
        usage = TokenUsage(
            input_tokens=getattr(msg.usage, "input_tokens", 0),
            output_tokens=getattr(msg.usage, "output_tokens", 0),
            cached_input_tokens=getattr(msg.usage, "cache_read_input_tokens", 0) or 0,
        )
        return LlmResponse(content=content, parsed_json=parsed, usage=usage, model_id=request.model_id)
