"""Tests for TodoRecitation."""

from __future__ import annotations

from packages.context.ext2.strategies.base import ContextItem, ContextState
from packages.context.ext2.todo_recitation import RECITATION_ITEM_ID, TodoRecitation


def test_goal_and_todos_always_anchored_at_tail() -> None:
    """Recitation block is always placed at the very end of state.items."""
    reciter = TodoRecitation()
    state = ContextState(
        items=[
            ContextItem(item_id="1", role="user", content="Start", step=1),
            ContextItem(
                item_id=RECITATION_ITEM_ID,
                role="system",
                content="Stale recitation",
                step=1,
            ),
            ContextItem(item_id="2", role="assistant", content="Middle", step=2),
        ],
        goal="Ship release v2.0",
        todos=["Run tests", "Tag release"],
    )
    updated = reciter.recite(state)
    assert updated.items[-1].item_id == RECITATION_ITEM_ID
    assert "Ship release v2.0" in updated.items[-1].content
    assert "Run tests" in updated.items[-1].content
    assert sum(1 for i in updated.items if i.item_id == RECITATION_ITEM_ID) == 1
