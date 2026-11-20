"""LLM request/response contracts, content blocks, token usage, and tool-pair checks.

Callers: LLM providers/router, context window/compactor, agent_core, and checkpoints.
Constraints: Every tool_result in a conversation must pair with a preceding tool_use.id.
"""

from __future__ import annotations

from collections.abc import Sequence
from enum import StrEnum
from typing import Annotated, Literal, TypeAlias

from pydantic import BaseModel, Field, model_validator

from packages.contracts.common import JsonDict
from packages.contracts.tool import ToolSpec


class LLMRole(StrEnum):
    """Message role within an LLM chat completion request."""

    user = "user"
    assistant = "assistant"
    system = "system"
    tool = "tool"


class StopReason(StrEnum):
    """Normalized model stop reason across LLM providers."""

    end_turn = "end_turn"
    tool_use = "tool_use"
    max_tokens = "max_tokens"
    stop_sequence = "stop_sequence"
    error = "error"


class TextBlock(BaseModel):
    """Plain text content block."""

    type: Literal["text"] = "text"
    text: str


class ToolUseBlock(BaseModel):
    """Model-emitted tool invocation block with a unique correlation id."""

    type: Literal["tool_use"] = "tool_use"
    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    input: JsonDict = Field(default_factory=dict)


class ToolResultBlock(BaseModel):
    """Tool execution output block correlated via tool_use_id."""

    type: Literal["tool_result"] = "tool_result"
    tool_use_id: str = Field(min_length=1)
    content: str | list[JsonDict] = ""
    is_error: bool = False


class ImageBlock(BaseModel):
    """Inline or referenced image content block."""

    type: Literal["image"] = "image"
    media_type: str = Field(min_length=1)
    data_or_ref: str = Field(min_length=1)


ContentBlock: TypeAlias = Annotated[
    TextBlock | ToolUseBlock | ToolResultBlock | ImageBlock,
    Field(discriminator="type"),
]


class LLMMessage(BaseModel):
    """Single message turn containing typed ContentBlock items."""

    role: LLMRole
    content: list[ContentBlock] = Field(min_length=1)

    @model_validator(mode="after")
    def _validate_blocks_for_role(self) -> LLMMessage:
        seen_tool_use_ids: set[str] = set()
        for block in self.content:
            if isinstance(block, ToolUseBlock):
                if self.role == LLMRole.user:
                    raise ValueError("User LLMMessage cannot contain tool_use blocks")
                if block.id in seen_tool_use_ids:
                    raise ValueError(f"Duplicate ToolUseBlock.id {block.id!r}")
                seen_tool_use_ids.add(block.id)
            elif isinstance(block, ToolResultBlock) and self.role == LLMRole.assistant:
                raise ValueError(
                    "Assistant LLMMessage cannot contain tool_result blocks"
                )
        return self


def validate_tool_pairs(
    messages: Sequence[LLMMessage],
    *,
    require_complete: bool = True,
) -> None:
    """Validate that tool_result blocks pair with preceding tool_use.id blocks."""
    pending_tool_uses: set[str] = set()

    for idx, msg in enumerate(messages):
        result_ids = [
            b.tool_use_id for b in msg.content if isinstance(b, ToolResultBlock)
        ]
        use_ids = [b.id for b in msg.content if isinstance(b, ToolUseBlock)]

        if result_ids:
            if not pending_tool_uses:
                raise ValueError(
                    f"Orphan tool_result at message index {idx} with no tool_use"
                )
            for tool_use_id in result_ids:
                if tool_use_id not in pending_tool_uses:
                    raise ValueError(
                        f"tool_result references invalid tool_use_id={tool_use_id!r}"
                    )
                pending_tool_uses.remove(tool_use_id)

        if pending_tool_uses:
            raise ValueError(
                f"Unpaired tool_use ids before index {idx}: {sorted(pending_tool_uses)}"
            )

        if use_ids:
            pending_tool_uses = set(use_ids)

    if require_complete and pending_tool_uses:
        raise ValueError(
            f"Trailing unpaired tool_use ids in messages: {sorted(pending_tool_uses)}"
        )


class Usage(BaseModel):
    """Token consumption metrics including prompt cache hits and writes."""

    tokens_in: int = Field(default=0, ge=0)
    tokens_out: int = Field(default=0, ge=0)
    cache_read_tokens: int = Field(default=0, ge=0)
    cache_write_tokens: int = Field(default=0, ge=0)


class LLMRequest(BaseModel):
    """Normalized LLM generation request passed through routing and providers."""

    model: str = Field(min_length=1)
    system: str = ""
    messages: list[LLMMessage]
    tools: list[ToolSpec] = Field(default_factory=list)
    max_tokens: int = Field(default=4096, gt=0)
    temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    cache_breakpoints: list[int] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_request(self) -> LLMRequest:
        validate_tool_pairs(self.messages, require_complete=True)
        for bp in self.cache_breakpoints:
            if bp < 0:
                raise ValueError("cache_breakpoints entries must be non-negative")
        return self


class LLMResponse(BaseModel):
    """Normalized LLM generation response returned by any provider."""

    content: list[ContentBlock]
    stop_reason: StopReason
    usage: Usage
    model: str = Field(min_length=1)
    raw_id: str | None = None


__all__ = [
    "ContentBlock",
    "ImageBlock",
    "LLMMessage",
    "LLMRequest",
    "LLMResponse",
    "LLMRole",
    "StopReason",
    "TextBlock",
    "ToolResultBlock",
    "ToolUseBlock",
    "Usage",
    "validate_tool_pairs",
]
