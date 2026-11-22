"""Tests for RollingSummaryStrategy."""

from __future__ import annotations

from packages.context.ext2.strategies.base import ContextItem, ContextState, apply_plan
from packages.context.ext2.strategies.rolling_summary import RollingSummaryStrategy


def test_rolling_summary_preserves_head_tail_and_flagged_facts() -> None:
    """Flagged/pinned items and pinned_facts survive rolling summary compaction."""
    items = [
        ContextItem(item_id="head-0", role="user", content="Initial prompt", step=0),
        ContextItem(
            item_id="mid-1",
            role="assistant",
            content="Middle chatter " * 25,
            step=1,
        ),
        ContextItem(
            item_id="mid-pinned",
            role="system",
            content="CRITICAL_FLAG: must keep port 8443",
            step=2,
            pinned=True,
        ),
        ContextItem(
            item_id="mid-3",
            role="assistant",
            content="More middle chatter " * 25,
            step=3,
        ),
        ContextItem(item_id="tail-4", role="user", content="Recent question", step=4),
        ContextItem(item_id="tail-5", role="assistant", content="Recent reply", step=5),
    ]
    state = ContextState(
        items=items,
        pinned_facts=["Database is PostgreSQL 16"],
    )
    strategy = RollingSummaryStrategy(keep_head=1, keep_tail=2)
    plan = strategy.plan(state, budget=180)
    new_state = apply_plan(state, plan)

    contents = "\n".join(i.content for i in new_state.items)
    assert "Initial prompt" in contents
    assert "CRITICAL_FLAG: must keep port 8443" in contents
    assert "Recent reply" in contents
    assert "Database is PostgreSQL 16" in new_state.pinned_facts
    assert new_state.total_tokens() <= 180
