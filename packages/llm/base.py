"""LLM provider protocol, streaming event contract, and token estimation helpers.

Callers: All packages/llm modules, router, client, and agent_core.
Constraints: Imports only contracts, llm.errors, and stdlib; zero db/upper-layer deps.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from enum import StrEnum
from typing import Any, Final, Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.llm import (
    ContentBlock,
    ImageBlock,
    LLMMessage,
    LLMRequest,
    LLMResponse,
    LLMRole,
    StopReason,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
    Usage,
    validate_tool_pairs,
)
from packages.llm.errors import LLMError

CHARS_PER_TOKEN_ESTIMATE: Final[int] = 4


class StreamEventType(StrEnum):
    """Discriminator for normalized incremental LLM streaming events."""

    text_delta = "text_delta"
    thinking_delta = "thinking_delta"
    tool_call_start = "tool_call_start"
    tool_call_delta = "tool_call_delta"
    tool_call_end = "tool_call_end"
    usage = "usage"
    message_stop = "message_stop"
    error = "error"


class StreamEvent(BaseModel):
    """Normalized incremental chunk emitted by LLMProvider.stream()."""

    model_config = ConfigDict(frozen=True)

    type: StreamEventType
    text: str = ""
    index: int = Field(default=0, ge=0)
    tool_call_id: str | None = None
    tool_name: str | None = None
    arguments_delta: str = ""
    usage: Usage | None = None
    stop_reason: StopReason | None = None
    model: str | None = None
    raw_id: str | None = None
    error_message: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ProviderCapabilities(BaseModel):
    """Static feature flags describing what an LLMProvider implementation supports."""

    model_config = ConfigDict(frozen=True)

    supports_tools: bool = True
    supports_vision: bool = True
    supports_streaming: bool = True
    supports_prompt_cache: bool = False
    supports_thinking: bool = False
    max_context_tokens: int = Field(default=200_000, gt=0)


@runtime_checkable
class LLMProvider(Protocol):
    """Uniform async provider interface for chat, streaming, and token counting."""

    @property
    def name(self) -> str:
        """Canonical provider identifier (e.g. 'anthropic', 'gemini', 'mock')."""

    @property
    def capabilities(self) -> ProviderCapabilities:
        """Capability metadata for this provider."""

    async def chat(self, request: LLMRequest) -> LLMResponse:
        """Execute a non-streaming completion request and return LLMResponse."""

    def stream(self, request: LLMRequest) -> AsyncIterator[StreamEvent]:
        """Execute a streaming completion request yielding normalized StreamEvents."""

    async def count_tokens(self, request: LLMRequest) -> int:
        """Estimate or measure prompt tokens required for request."""


def unwrap_secret(value: Any) -> str | None:
    """Extract a stripped plaintext string from a SecretStr-like object or string."""
    if value is None:
        return None
    get_secret = getattr(value, "get_secret_value", None)
    cleaned = str(get_secret() if callable(get_secret) else value).strip()
    return cleaned or None


def estimate_text_tokens(text: str) -> int:
    """Estimate token count for plain text using a deterministic 4-char heuristic."""
    if not text:
        return 0
    return max(
        1, (len(text) + CHARS_PER_TOKEN_ESTIMATE - 1) // CHARS_PER_TOKEN_ESTIMATE
    )


def estimate_request_tokens(request: LLMRequest) -> int:
    """Estimate total input tokens across system prompt, messages, and tool specs."""
    parts: list[str] = [request.system]
    for msg in request.messages:
        for block in msg.content:
            if isinstance(block, TextBlock):
                parts.append(block.text)
            elif isinstance(block, ToolUseBlock):
                parts.append(block.name)
                parts.append(
                    json.dumps(block.input, sort_keys=True, ensure_ascii=False)
                )
            elif isinstance(block, ToolResultBlock):
                content = block.content
                if isinstance(content, str):
                    parts.append(content)
                else:
                    parts.append(
                        json.dumps(content, sort_keys=True, ensure_ascii=False)
                    )
            elif isinstance(block, ImageBlock):
                parts.append(block.media_type)
    for spec in request.tools:
        parts.append(spec.name)
        parts.append(spec.description)
        parts.append(json.dumps(spec.json_schema, sort_keys=True, ensure_ascii=False))
    total_chars = sum(len(part) for part in parts if part)
    if total_chars == 0:
        return 0
    return max(
        1,
        (total_chars + CHARS_PER_TOKEN_ESTIMATE - 1) // CHARS_PER_TOKEN_ESTIMATE,
    )


__all__ = [
    "CHARS_PER_TOKEN_ESTIMATE",
    "ContentBlock",
    "ImageBlock",
    "LLMError",
    "LLMMessage",
    "LLMProvider",
    "LLMRequest",
    "LLMResponse",
    "LLMRole",
    "ProviderCapabilities",
    "StopReason",
    "StreamEvent",
    "StreamEventType",
    "TextBlock",
    "ToolResultBlock",
    "ToolUseBlock",
    "Usage",
    "estimate_request_tokens",
    "estimate_text_tokens",
    "unwrap_secret",
    "validate_tool_pairs",
]
