"""Sliding history window selection that preserves tool_use/tool_result pairs.

Callers: packages/context/compactor.py and ContextManager.
Constraints: Selected message slices never orphan a tool_use or tool_result block.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from packages.context.token_budget import estimate_messages_tokens
from packages.contracts.llm import (
    LLMMessage,
    LLMRole,
    ToolResultBlock,
    ToolUseBlock,
    validate_tool_pairs,
)


@dataclass(frozen=True, slots=True)
class HistoryWindowResult:
    """Output of slicing conversation history to fit a token budget."""

    kept_messages: list[LLMMessage]
    dropped_messages: list[LLMMessage]
    total_tokens: int


def group_tool_turns(messages: Sequence[LLMMessage]) -> list[list[LLMMessage]]:
    """Group messages into indivisible turns so tool_use and tool_result stay paired."""
    groups: list[list[LLMMessage]] = []
    idx = 0
    total = len(messages)

    while idx < total:
        msg = messages[idx]
        pending_ids = {
            block.id for block in msg.content if isinstance(block, ToolUseBlock)
        }
        if not pending_ids:
            groups.append([msg])
            idx += 1
            continue

        group = [msg]
        idx += 1
        while idx < total and pending_ids:
            nxt = messages[idx]
            result_ids = {
                b.tool_use_id for b in nxt.content if isinstance(b, ToolResultBlock)
            }
            if not result_ids:
                break
            group.append(nxt)
            pending_ids.difference_update(result_ids)
            idx += 1
        groups.append(group)

    return groups


def _is_valid_tail(messages: Sequence[LLMMessage]) -> bool:
    try:
        validate_tool_pairs(messages, require_complete=False)
    except ValueError:
        return False
    return True


def select_history_window(
    messages: Sequence[LLMMessage],
    *,
    max_tokens: int,
    min_recent_turns: int = 1,
    preserve_first_user: bool = False,
) -> HistoryWindowResult:
    """Select newest cohesive turns within max_tokens without breaking tool pairs."""
    if max_tokens < 0:
        raise ValueError("max_tokens must be >= 0")
    if min_recent_turns < 0:
        raise ValueError("min_recent_turns must be >= 0")
    if not messages:
        return HistoryWindowResult(
            kept_messages=[], dropped_messages=[], total_tokens=0
        )

    groups = group_tool_turns(messages)
    anchor_group: list[LLMMessage] = []
    tail_groups = groups
    anchor_tokens = 0

    if (
        preserve_first_user
        and groups[0][0].role == LLMRole.user
        and not any(isinstance(b, ToolResultBlock) for b in groups[0][0].content)
    ):
        anchor_group = groups[0]
        anchor_tokens = estimate_messages_tokens(anchor_group)
        tail_groups = groups[1:]

    budget_remaining = max(0, max_tokens - anchor_tokens)
    selected_reversed: list[list[LLMMessage]] = []
    accumulated = 0

    for group in reversed(tail_groups):
        group_tokens = estimate_messages_tokens(group)
        within_budget = accumulated + group_tokens <= budget_remaining
        needs_min = len(selected_reversed) < min_recent_turns
        if within_budget or needs_min:
            selected_reversed.append(group)
            accumulated += group_tokens
        else:
            break

    kept_tail_count = len(selected_reversed)
    dropped_count = len(tail_groups) - kept_tail_count
    dropped: list[LLMMessage] = [
        msg for grp in tail_groups[:dropped_count] for msg in grp
    ]
    kept: list[LLMMessage] = list(anchor_group)
    for grp in reversed(selected_reversed):
        kept.extend(grp)

    while kept and not _is_valid_tail(kept):
        # Drop leading unpaired tool_result turn if caller input had malformed edge.
        first = kept.pop(0)
        dropped.append(first)

    return HistoryWindowResult(
        kept_messages=kept,
        dropped_messages=dropped,
        total_tokens=estimate_messages_tokens(kept),
    )


__all__ = ["HistoryWindowResult", "group_tool_turns", "select_history_window"]
