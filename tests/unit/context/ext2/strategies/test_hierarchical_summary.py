"""Tests for HierarchicalSummaryStrategy."""

from __future__ import annotations

from packages.context.ext2.strategies.base import ContextItem, ContextState, apply_plan
from packages.context.ext2.strategies.hierarchical_summary import (
    HierarchicalSummaryStrategy,
)


def test_hierarchical_summary_keeps_200_steps_under_budget() -> None:
    """A 200-step task compacts below the target token budget."""
    items = [
        ContextItem(
            item_id=f"s-{i}",
            role="assistant",
            content=f"Step {i}: analyzed module_{i} and recorded metrics",
            step=i,
        )
        for i in range(200)
    ]
    state = ContextState(
        items=items,
        goal="Complete 200-step audit",
        pinned_facts=["Keep SLA <= 200ms"],
    )
    budget = 400
    strategy = HierarchicalSummaryStrategy(chunk_size=10, keep_tail=4)
    plan = strategy.plan(state, budget=budget)
    new_state = apply_plan(state, plan)

    assert state.total_tokens() > budget
    assert new_state.total_tokens() <= budget
    assert "Keep SLA <= 200ms" in new_state.pinned_facts
    assert new_state.items[-1].item_id == "s-199"
