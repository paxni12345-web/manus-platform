"""Unit tests for packages/context/history_window.py."""

from __future__ import annotations

from packages.context.history_window import group_tool_turns, select_history_window
from packages.contracts.llm import (
    LLMMessage,
    LLMRole,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
    validate_tool_pairs,
)


def _tool_turn(idx: int, payload_size: int = 120) -> list[LLMMessage]:
    call_id = f"call_{idx}"
    return [
        LLMMessage(
            role=LLMRole.assistant,
            content=[
                ToolUseBlock(
                    id=call_id,
                    name="read_file",
                    input={"path": f"src/mod_{idx}.py"},
                )
            ],
        ),
        LLMMessage(
            role=LLMRole.user,
            content=[
                ToolResultBlock(
                    tool_use_id=call_id,
                    content=f"turn-{idx}-" + ("a" * payload_size),
                )
            ],
        ),
    ]


def test_group_tool_turns_keeps_pairs_together() -> None:
    """Assistant tool calls and user tool results group into atomic units."""
    messages = [
        LLMMessage(role=LLMRole.user, content=[TextBlock(text="Start task")]),
        *_tool_turn(1, 20),
        *_tool_turn(2, 20),
    ]
    groups = group_tool_turns(messages)
    assert len(groups) == 3
    assert len(groups[0]) == 1
    assert len(groups[1]) == 2
    assert len(groups[2]) == 2


def test_select_history_window_never_breaks_tool_pairs() -> None:
    """Dropping old history stops cleanly on turn boundaries without orphan pairs."""
    messages = [
        LLMMessage(role=LLMRole.user, content=[TextBlock(text="Initial prompt")]),
        *_tool_turn(1, 300),
        *_tool_turn(2, 300),
        *_tool_turn(3, 120),
    ]
    result = select_history_window(messages, max_tokens=150, min_recent_turns=1)

    assert len(result.dropped_messages) >= 2
    assert len(result.kept_messages) >= 2
    validate_tool_pairs(result.kept_messages, require_complete=True)
    kept_text = str([b for m in result.kept_messages for b in m.content])
    assert "call_3" in kept_text
    assert "call_1" not in kept_text


def test_select_history_window_preserves_first_user_and_min_turns() -> None:
    """`preserve_first_user` keeps the initial user ask while dropping middle turns."""
    first = LLMMessage(
        role=LLMRole.user, content=[TextBlock(text="Original user goal")]
    )
    messages = [
        first,
        *_tool_turn(1, 400),
        *_tool_turn(2, 400),
        *_tool_turn(3, 80),
    ]
    result = select_history_window(
        messages,
        max_tokens=160,
        min_recent_turns=1,
        preserve_first_user=True,
    )
    assert result.kept_messages[0] == first
    assert len(result.dropped_messages) >= 2
    validate_tool_pairs(result.kept_messages, require_complete=True)
