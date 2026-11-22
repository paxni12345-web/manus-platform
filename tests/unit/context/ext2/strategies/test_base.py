"""Contract tests for all CompactionStrategy implementations."""

from __future__ import annotations

import pytest

from packages.context.ext2.strategies import (
    CompactionStrategy,
    ContextItem,
    ContextState,
    ExtractiveNotesStrategy,
    HierarchicalSummaryStrategy,
    ImageDownscaleStrategy,
    RollingSummaryStrategy,
    ToolOutputEvictionStrategy,
    apply_plan,
)


def _sample_state() -> ContextState:
    items = [
        ContextItem(
            item_id=f"item-{i}",
            role="user" if i % 2 == 0 else "tool",
            content=f"Step {i} value={i * 10} details " + ("x" * 160),
            step=i,
            kind="tool_output" if i % 2 == 1 else "message",
            pinned=(i == 0),
        )
        for i in range(12)
    ]
    items.append(
        ContextItem(
            item_id="img-1",
            role="user",
            content="screenshot-1",
            tokens=300,
            step=12,
            kind="image",
        )
    )
    items.append(
        ContextItem(
            item_id="img-2",
            role="user",
            content="screenshot-2",
            tokens=300,
            step=13,
            kind="image",
        )
    )
    return ContextState(
        items=items,
        goal="Complete contract verification",
        pinned_facts=["Never drop safety rule #1"],
        todos=["Run contract suite"],
    )


@pytest.mark.parametrize(
    "strategy",
    [
        ToolOutputEvictionStrategy(),
        RollingSummaryStrategy(),
        HierarchicalSummaryStrategy(chunk_size=3, keep_tail=2),
        ExtractiveNotesStrategy(),
        ImageDownscaleStrategy(),
    ],
)
def test_all_strategies_satisfy_contract(strategy: CompactionStrategy) -> None:
    """Every strategy implements CompactionStrategy and preserves pinned facts."""
    assert isinstance(strategy, CompactionStrategy)
    state = _sample_state()
    plan = strategy.plan(state, budget=400)
    assert plan.strategy_name == strategy.name
    assert plan.estimated_tokens_before == state.total_tokens()
    assert plan.estimated_tokens_after <= plan.estimated_tokens_before
    new_state = apply_plan(state, plan)
    assert "Never drop safety rule #1" in new_state.pinned_facts
