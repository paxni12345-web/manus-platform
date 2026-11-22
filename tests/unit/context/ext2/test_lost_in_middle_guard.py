"""Tests for LostInMiddleGuard."""

from __future__ import annotations

from packages.context.ext2.lost_in_middle_guard import LostInMiddleGuard
from packages.context.ext2.strategies.base import ContextItem, ContextState


def test_critical_items_moved_out_of_middle_in_long_context() -> None:
    """Critical items in the middle third are flagged and relocated to head/tail."""
    items = [
        ContextItem(
            item_id=f"i-{i}",
            role="user",
            content=f"msg {i}",
            step=i,
            pinned=(i == 4),
        )
        for i in range(9)
    ]
    state = ContextState(items=items)
    guard = LostInMiddleGuard(min_items_for_risk=6)

    report = guard.assess_risk(state)
    assert report.high_risk is True
    assert report.at_risk_item_ids == ["i-4"]

    repositioned = guard.reposition(state, anchor="head")
    assert repositioned.items[0].item_id == "i-4"
    assert guard.assess_risk(repositioned).high_risk is False
