"""Tests for WorkingMemory tier."""

from __future__ import annotations

from packages.context.ext2.strategies.base import ContextItem
from packages.context.ext2.tiers.working_memory import WorkingMemory


def test_working_memory_enforces_token_and_item_caps() -> None:
    """Working memory never exceeds max_items or max_tokens for non-pinned items."""
    wm = WorkingMemory(max_tokens=100, max_items=3)
    for idx in range(6):
        wm.add(
            ContextItem(
                item_id=f"w-{idx}",
                role="assistant",
                content="x" * 160,
                tokens=40,
                step=idx,
            )
        )
    assert len(wm.items()) <= 3
    assert wm.total_tokens() <= 100
    assert wm.items()[-1].item_id == "w-5"
