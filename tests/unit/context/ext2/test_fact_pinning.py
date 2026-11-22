"""Tests for FactPinningRegistry."""

from __future__ import annotations

from packages.context.ext2.fact_pinning import FactPinningRegistry
from packages.context.ext2.strategies.base import ContextItem, ContextState, apply_plan
from packages.context.ext2.strategies.rolling_summary import RollingSummaryStrategy


def test_pinned_facts_survive_ten_compaction_rounds() -> None:
    """Pinned facts remain 100% intact across 10 consecutive compaction rounds."""
    registry = FactPinningRegistry()
    registry.pin("c1", "NEVER delete production tables", category="prohibition")
    registry.pin("c2", "Max retry budget is 3 attempts", category="number")

    state = ContextState(
        items=[
            ContextItem(item_id=f"m{i}", role="user", content=f"work {i} " * 20, step=i)
            for i in range(10)
        ]
    )
    state = registry.apply_to_state(state)
    strategy = RollingSummaryStrategy(keep_head=1, keep_tail=2)

    for round_idx in range(10):
        state = state.model_copy(
            update={
                "items": [
                    *state.items,
                    ContextItem(
                        item_id=f"r-{round_idx}",
                        role="assistant",
                        content=f"Round {round_idx} output " * 30,
                        step=10 + round_idx,
                    ),
                ]
            }
        )
        plan = strategy.plan(state, budget=200)
        state = registry.apply_to_state(apply_plan(state, plan))
        assert registry.verify_preserved(state) == []
