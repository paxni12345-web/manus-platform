"""Unit tests for packages/context/dedupe.py."""

from __future__ import annotations

from packages.context.dedupe import dedupe_observations, dedupe_strings
from packages.contracts.llm import (
    LLMMessage,
    LLMRole,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
)


def test_dedupe_observations_collapses_older_duplicates() -> None:
    """Identical older blocks >= min_chars collapse while keeping first & recent."""
    repeated = "Directory listing output line " + ("src/app.py " * 10)
    messages = [
        LLMMessage(role=LLMRole.user, content=[TextBlock(text=repeated)]),
        LLMMessage(
            role=LLMRole.assistant,
            content=[ToolUseBlock(id="t1", name="ls", input={"path": "."})],
        ),
        LLMMessage(
            role=LLMRole.user,
            content=[ToolResultBlock(tool_use_id="t1", content=repeated)],
        ),
        LLMMessage(role=LLMRole.assistant, content=[TextBlock(text="Latest note")]),
        LLMMessage(role=LLMRole.user, content=[TextBlock(text=repeated)]),
    ]

    result = dedupe_observations(
        messages,
        min_chars=40,
        keep_recent_messages=2,
    )
    assert result.collapsed_blocks == 1
    assert result.saved_chars > 50

    first_blk = result.messages[0].content[0]
    collapsed_blk = result.messages[2].content[0]
    recent_blk = result.messages[4].content[0]
    assert isinstance(first_blk, TextBlock) and first_blk.text == repeated
    assert isinstance(collapsed_blk, ToolResultBlock)
    assert "[Duplicate observation collapsed" in str(collapsed_blk.content)
    assert isinstance(recent_blk, TextBlock) and recent_blk.text == repeated


def test_dedupe_ignores_short_blocks_and_dedupe_strings_preserves_order() -> None:
    """Short repeated blocks remain untouched; dedupe_strings preserves first-seen."""
    messages = [
        LLMMessage(role=LLMRole.user, content=[TextBlock(text="ok")]),
        LLMMessage(role=LLMRole.assistant, content=[TextBlock(text="ok")]),
        LLMMessage(role=LLMRole.user, content=[TextBlock(text="ok")]),
    ]
    result = dedupe_observations(messages, min_chars=20, keep_recent_messages=0)
    assert result.collapsed_blocks == 0
    assert result.saved_chars == 0

    deduped = dedupe_strings(["  alpha ", "beta", "alpha", "", "gamma", "beta"])
    assert deduped == ["  alpha ", "beta", "gamma"]
