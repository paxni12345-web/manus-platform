"""Unit tests for packages/agent_core/budget.py.

Covers: Cost Guard default limits ($1.00 / 80 steps / 1800s), single warnings at
80% and 95%, hard stop at 100% with BudgetExceededError, and input validation.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.agent_core.budget import (
    BudgetDimension,
    BudgetExceededError,
    BudgetTracker,
)
from packages.contracts.common import JsonDict, TaskId, new_task_id
from packages.contracts.errors import ErrorCode
from packages.contracts.events.base import EventType
from packages.contracts.task import TaskBudget


class _StubEmitter:
    def __init__(self) -> None:
        self.events: list[tuple[TaskId, EventType, JsonDict]] = []

    async def emit(
        self, task_id: TaskId, event_type: EventType, payload: JsonDict
    ) -> None:
        self.events.append((task_id, event_type, payload))


def test_default_budget_limits_and_remaining() -> None:
    """BudgetTracker defaults match $1.00 USD / 80 steps / 1800 seconds."""
    tracker = BudgetTracker()
    assert tracker.budget.max_usd == Decimal("1.00")
    assert tracker.budget.max_steps == 80
    assert tracker.budget.max_seconds == 1800
    assert tracker.exceeded() is False
    rem = tracker.remaining()
    assert rem.usd == Decimal("1.00")
    assert rem.steps == 80
    assert rem.seconds == 1800


async def test_warns_once_at_80_and_95_and_emits_events() -> None:
    """BudgetTracker emits each 80% and 95% warning at most once across dimensions."""
    tracker = BudgetTracker.from_task_budget(
        TaskBudget(max_usd=Decimal("1.00"), max_steps=10, max_seconds=100)
    )
    emitter = _StubEmitter()
    tid = new_task_id()

    w0 = await tracker.check_and_emit(tid, emitter, cost_usd=Decimal("0.79"), steps=1)
    assert w0 == []
    assert len(emitter.events) == 0

    w1 = await tracker.check_and_emit(tid, emitter, cost_usd=Decimal("0.01"), steps=1)
    assert [w.pct for w in w1] == [80]
    assert list(tracker.emitted_warnings) == [80]

    # Re-crossing 80% via steps never duplicates 80% warning
    w_dup = await tracker.check_and_emit(tid, emitter, steps=6)
    assert w_dup == []

    # Reaching 95% via elapsed seconds emits 95% once
    w2 = await tracker.check_and_emit(tid, emitter, elapsed_seconds=95)
    assert [w.pct for w in w2] == [95]
    assert list(tracker.emitted_warnings) == [80, 95]

    w_dup2 = await tracker.check_and_emit(tid, emitter, cost_usd=Decimal("0.16"))
    assert w_dup2 == []
    assert [e[2]["pct"] for e in emitter.events] == [80, 95]
    assert all(e[1] == EventType.budget_warning for e in emitter.events)


def test_cut_at_100_percent_for_each_dimension() -> None:
    """Reaching 100% of USD, steps, or wall-clock triggers BudgetExceededError."""
    now = [10.0]
    tracker = BudgetTracker(
        usd=Decimal("0.50"),
        steps=5,
        seconds=60,
        clock=lambda: now[0],
    )
    tracker.start_timer()

    tracker.record_step(cost_usd=Decimal("0.50"))
    assert tracker.exceeded_dimensions() == (BudgetDimension.usd,)
    assert tracker.exceeded() is True
    with pytest.raises(BudgetExceededError) as exc_info:
        tracker.raise_if_exceeded()
    assert exc_info.value.code == ErrorCode.QUOTA_EXCEEDED
    assert BudgetDimension.usd in exc_info.value.dimensions

    # Advance monotonic clock and steps to hit all three dimensions
    now[0] = 75.0
    tracker.record(steps=4)
    status = tracker.status()
    assert set(status.exceeded_dimensions) == {
        BudgetDimension.usd,
        BudgetDimension.steps,
        BudgetDimension.seconds,
    }
    assert status.elapsed_seconds == 65
    assert tracker.remaining().seconds == 0


def test_rejects_float_bool_and_negative_inputs() -> None:
    """Decimal checks reject float/bool/negative values strictly."""
    with pytest.raises(TypeError):
        BudgetTracker(usd=1.0)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        BudgetTracker(spent_usd=True)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        BudgetTracker(steps_used=-1)

    tracker = BudgetTracker()
    with pytest.raises(TypeError):
        tracker.record(cost_usd=0.25)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        tracker.record(cost_usd=Decimal("-0.01"))
    with pytest.raises(ValueError):
        tracker.record(steps=-1)
