"""Context window token budget calculation and >70% compaction triggers.

Callers: packages/context/compactor.py, history_window.py, ContextManager.
Constraints: Imports only contracts, config, llm.base, and stdlib; zero upper deps.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from packages.config.limits import CONTEXT_COMPACTION_THRESHOLD
from packages.contracts.llm import (
    ImageBlock,
    LLMMessage,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
)
from packages.contracts.tool import ToolSpec
from packages.llm.base import CHARS_PER_TOKEN_ESTIMATE, estimate_text_tokens

IMAGE_TOKEN_ESTIMATE: Final[int] = 256
MESSAGE_OVERHEAD_TOKENS: Final[int] = 4


def estimate_block_tokens(block: object) -> int:
    """Estimate token consumption for a single typed ContentBlock."""
    if isinstance(block, TextBlock):
        return estimate_text_tokens(block.text)
    if isinstance(block, ToolUseBlock):
        encoded = json.dumps(block.input, sort_keys=True, ensure_ascii=False)
        return estimate_text_tokens(block.name) + estimate_text_tokens(encoded) + 6
    if isinstance(block, ToolResultBlock):
        content = block.content
        text = (
            content
            if isinstance(content, str)
            else json.dumps(content, sort_keys=True, ensure_ascii=False)
        )
        return estimate_text_tokens(text) + 4
    if isinstance(block, ImageBlock):
        return IMAGE_TOKEN_ESTIMATE
    return max(1, len(str(block)) // CHARS_PER_TOKEN_ESTIMATE)


def estimate_message_tokens(message: LLMMessage) -> int:
    """Estimate tokens for one LLMMessage including per-turn framing overhead."""
    block_total = sum(estimate_block_tokens(b) for b in message.content)
    return MESSAGE_OVERHEAD_TOKENS + block_total


def estimate_messages_tokens(messages: Sequence[LLMMessage]) -> int:
    """Estimate cumulative tokens across a sequence of LLMMessage objects."""
    return sum(estimate_message_tokens(msg) for msg in messages)


def estimate_tools_tokens(tools: Sequence[ToolSpec]) -> int:
    """Estimate serialized prompt tokens required for tool definitions."""
    total = 0
    for spec in tools:
        schema_str = json.dumps(spec.json_schema, sort_keys=True, ensure_ascii=False)
        total += (
            estimate_text_tokens(spec.name)
            + estimate_text_tokens(spec.description)
            + estimate_text_tokens(schema_str)
            + 8
        )
    return total


@dataclass(frozen=True, slots=True)
class TokenAllocation:
    """Per-section context token accounting and threshold status."""

    system_tokens: int
    tools_tokens: int
    notes_tokens: int
    history_tokens: int
    observation_tokens: int
    context_window: int
    compaction_threshold: float = CONTEXT_COMPACTION_THRESHOLD

    @property
    def total_tokens(self) -> int:
        """Total estimated tokens across all context sections."""
        return (
            self.system_tokens
            + self.tools_tokens
            + self.notes_tokens
            + self.history_tokens
            + self.observation_tokens
        )

    @property
    def utilization(self) -> float:
        """Fraction of the effective context window currently occupied."""
        return self.total_tokens / self.context_window

    @property
    def compaction_limit_tokens(self) -> int:
        """Token count corresponding to compaction_threshold of the window."""
        return int(self.context_window * self.compaction_threshold)

    @property
    def needs_compaction(self) -> bool:
        """Return True when total tokens strictly exceed the compaction threshold."""
        return self.total_tokens > self.compaction_limit_tokens

    @property
    def remaining_tokens(self) -> int:
        """Remaining headroom tokens inside the effective context window."""
        return max(0, self.context_window - self.total_tokens)

    @property
    def history_budget_tokens(self) -> int:
        """Available token budget for history before triggering compaction."""
        fixed = (
            self.system_tokens
            + self.tools_tokens
            + self.notes_tokens
            + self.observation_tokens
        )
        return max(0, self.compaction_limit_tokens - fixed)


class TokenBudgetTracker:
    """Calculates context token budgets and determines when compaction triggers."""

    def __init__(
        self,
        *,
        context_window: int = 200_000,
        reserve_output_tokens: int = 0,
        compaction_threshold: float = CONTEXT_COMPACTION_THRESHOLD,
    ) -> None:
        if context_window <= 0:
            raise ValueError("context_window must be > 0")
        if reserve_output_tokens < 0 or reserve_output_tokens >= context_window:
            raise ValueError("reserve_output_tokens must be in [0, context_window)")
        if not 0.0 < compaction_threshold < 1.0:
            raise ValueError("compaction_threshold must be strictly between 0 and 1")
        self.context_window = context_window
        self.reserve_output_tokens = reserve_output_tokens
        self.compaction_threshold = compaction_threshold

    @property
    def effective_window(self) -> int:
        """Available input token window after subtracting output reservation."""
        return self.context_window - self.reserve_output_tokens

    def measure(
        self,
        *,
        system: str = "",
        tools: Sequence[ToolSpec] = (),
        notes: str | Sequence[str] = "",
        history: Sequence[LLMMessage] = (),
        observation: str = "",
    ) -> TokenAllocation:
        """Measure token breakdown across system, tools, notes, history, and obs."""
        notes_text = (
            notes
            if isinstance(notes, str)
            else "\n".join(part for part in notes if part)
        )
        return TokenAllocation(
            system_tokens=estimate_text_tokens(system),
            tools_tokens=estimate_tools_tokens(tools),
            notes_tokens=estimate_text_tokens(notes_text),
            history_tokens=estimate_messages_tokens(history),
            observation_tokens=estimate_text_tokens(observation),
            context_window=self.effective_window,
            compaction_threshold=self.compaction_threshold,
        )

    def should_compact(self, allocation: TokenAllocation) -> bool:
        """Return True when allocation exceeds the configured compaction threshold."""
        return allocation.needs_compaction


__all__ = [
    "IMAGE_TOKEN_ESTIMATE",
    "MESSAGE_OVERHEAD_TOKENS",
    "TokenAllocation",
    "TokenBudgetTracker",
    "estimate_block_tokens",
    "estimate_message_tokens",
    "estimate_messages_tokens",
    "estimate_tools_tokens",
]
