"""Outbound Ports (typing.Protocol) — ranh giới chống rò rỉ SDK bên thứ ba vào lõi nghiệp vụ."""

from .llm import LlmClient, LlmRequest, LlmResponse, TokenUsage

__all__ = ["LlmClient", "LlmRequest", "LlmResponse", "TokenUsage"]
