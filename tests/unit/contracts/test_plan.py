"""Unit tests for Plan and TodoItem invariant enforcement.

Target: packages/contracts/plan.py.
Constraints: Ensures Plan allows <= 1 item with status == 'in_progress'.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from packages.contracts.plan import Plan, TodoItem, TodoStatus


def test_plan_accepts_zero_or_one_in_progress_item() -> None:
    """Plan accepts empty plans and plans with at most one in_progress item."""
    assert Plan().items == []

    plan = Plan(
        items=[
            TodoItem(id="1", text="Fetch dataset", status=TodoStatus.done),
            TodoItem(id="2", text="Analyze trends", status=TodoStatus.in_progress),
            TodoItem(id="3", text="Write summary", status=TodoStatus.pending),
            TodoItem(id="4", text="Publish draft", status=TodoStatus.blocked),
        ]
    )
    reloaded = Plan.model_validate_json(plan.model_dump_json())
    assert reloaded == plan


def test_plan_rejects_two_in_progress_items() -> None:
    """Plan must reject two or more simultaneous in_progress items."""
    with pytest.raises(ValidationError, match="at most 1"):
        Plan(
            items=[
                TodoItem(id="1", text="Step one", status=TodoStatus.in_progress),
                TodoItem(id="2", text="Step two", status=TodoStatus.in_progress),
            ]
        )
