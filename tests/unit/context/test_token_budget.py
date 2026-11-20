"""Unit tests for packages/context/token_budget.py."""

from __future__ import annotations

from packages.config.limits import CONTEXT_COMPACTION_THRESHOLD
from packages.context.token_budget import (
    TokenAllocation,
    TokenBudgetTracker,
    estimate_block_tokens,
    estimate_message_tokens,
    estimate_messages_tokens,
    estimate_tools_tokens,
)
from packages.contracts.llm import (
    ImageBlock,
    LLMMessage,
    LLMRole,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
)
from packages.contracts.tool import ToolSpec


def test_compaction_trigger_boundary() -> None:
    """Compaction triggers strictly at or above the configured threshold."""
    tracker = TokenBudgetTracker(context_window=100, compaction_threshold=0.70)
    below = TokenAllocation(
        system_tokens=20,
        tools_tokens=10,
        notes_tokens=10,
        history_tokens=29,
        observation_tokens=0,
        context_window=100,
    )
    at_limit = TokenAllocation(
        system_tokens=20,
        tools_tokens=10,
        notes_tokens=10,
        history_tokens=30,
        observation_tokens=0,
        context_window=100,
    )
    above = TokenAllocation(
        system_tokens=20,
        tools_tokens=10,
        notes_tokens=10,
        history_tokens=35,
        observation_tokens=0,
        context_window=100,
    )

    assert tracker.compaction_threshold == CONTEXT_COMPACTION_THRESHOLD
    assert below.utilization < 0.70
    assert not tracker.should_compact(below)
    assert at_limit.utilization == 0.70
    assert not tracker.should_compact(at_limit)
    assert tracker.should_compact(above)


def test_reserve_output_tokens_and_budget_headroom() -> None:
    """Reserved output tokens reduce effective window and history headroom."""
    tracker = TokenBudgetTracker(
        context_window=1_000,
        reserve_output_tokens=200,
        compaction_threshold=0.70,
    )
    assert tracker.effective_window == 800

    allocation = tracker.measure(
        system="x" * 400,  # ~100 tokens
        tools=[
            ToolSpec(
                name="read_file",
                description="Read workspace file",
                json_schema={
                    "type": "object",
                    "properties": {"path": {"type": "string"}},
                },
            )
        ],
        notes="y" * 200,  # ~50 tokens
        history=[LLMMessage(role=LLMRole.user, content=[TextBlock(text="z" * 400)])],
        observation="w" * 80,
    )
    assert allocation.context_window == 800
    assert allocation.compaction_limit_tokens == 560
    assert allocation.remaining_tokens >= 0
    assert allocation.history_budget_tokens >= 0
    assert allocation.history_budget_tokens < 560


def test_block_and_tool_token_estimation() -> None:
    """Estimators cover text, tool use/result, image blocks, and ToolSpecs."""
    text_toks = estimate_block_tokens(TextBlock(text="abcd" * 10))
    use_toks = estimate_block_tokens(
        ToolUseBlock(id="tu_1", name="search", input={"query": "postgres"})
    )
    res_toks = estimate_block_tokens(
        ToolResultBlock(tool_use_id="tu_1", content="result body", is_error=False)
    )
    img_toks = estimate_block_tokens(
        ImageBlock(media_type="image/png", data_or_ref="s3://bucket/frame.png")
    )
    assert text_toks > 0
    assert use_toks > 0
    assert res_toks > 0
    assert img_toks == 256

    msg = LLMMessage(
        role=LLMRole.assistant,
        content=[
            TextBlock(text="calling tool"),
            ToolUseBlock(id="u1", name="t", input={}),
        ],
    )
    assert estimate_message_tokens(msg) >= text_toks
    assert estimate_messages_tokens([msg, msg]) == 2 * estimate_message_tokens(msg)
    assert estimate_tools_tokens(()) == 0
    assert (
        estimate_tools_tokens(
            [
                ToolSpec(
                    name="bash", description="Run shell", json_schema={"type": "object"}
                )
            ]
        )
        > 0
    )
