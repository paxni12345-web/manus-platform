"""Tests for ExtractiveNotesStrategy."""

from __future__ import annotations

from packages.context.ext2.strategies.base import ContextItem, ContextState, apply_plan
from packages.context.ext2.strategies.extractive_notes import ExtractiveNotesStrategy


def test_extractive_notes_preserves_exact_numbers() -> None:
    """Important numbers and decisions are preserved verbatim without rounding."""
    verbose_prose = (
        "We spent a long time reviewing the quarterly report in detail across teams.\n"
        "Revenue target is 42.75% growth and capex limit is $1250000.\n"
        "Everyone agreed on next Tuesday after a very long and winding discussion "
        + ("background context " * 30)
    )
    state = ContextState(
        items=[
            ContextItem(
                item_id="old-1", role="assistant", content=verbose_prose, step=1
            ),
            ContextItem(item_id="recent-1", role="user", content="Proceed", step=2),
            ContextItem(item_id="recent-2", role="assistant", content="Done", step=3),
        ]
    )
    strategy = ExtractiveNotesStrategy(keep_recent=2)
    plan = strategy.plan(state, budget=120)
    new_state = apply_plan(state, plan)

    joined = "\n".join(i.content for i in new_state.items)
    assert "42.75%" in joined
    assert "1250000" in joined
    assert new_state.total_tokens() < state.total_tokens()
