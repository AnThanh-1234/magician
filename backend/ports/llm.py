"""Port `LlmClient` tách biệt hoàn toàn lớp gọi LLM khỏi lõi Compiler & Runtime."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass(frozen=True)
class TokenUsage:
    input_tokens: int = 0
    output_tokens: int = 0
    cached_input_tokens: int = 0

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens


@dataclass(frozen=True)
class LlmRequest:
    model_id: str
    system_prompt: str
    user_prompt: str
    json_schema: dict[str, Any] | None = None
    max_tokens: int = 4096
    temperature: float = 0.0
    metadata: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class LlmResponse:
    content: str
    parsed_json: dict[str, Any] | None = None
    usage: TokenUsage = field(default_factory=TokenUsage)
    model_id: str = ""
    from_cache: bool = False


class LlmClient(Protocol):
    """Giao diện chuẩn cho mọi LLM adapter (Anthropic, Enterprise BYOK, Local vLLM, Fake test)."""

    def complete(self, request: LlmRequest) -> LlmResponse: ...
