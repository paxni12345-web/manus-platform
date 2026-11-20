"""Unit tests for thread-safe exact Decimal CostTracker and thresholds."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

import pytest

from packages.contracts.errors import ErrorCode
from packages.observability.cost_tracker import (
    BUDGET_THRESHOLDS,
    BudgetExceededError,
    BudgetThresholdEvent,
    CostTracker,
)
from tests.fixtures.factories import make_usage_record


def test_exact_decimal_accumulation_and_validation() -> None:
    tracker = CostTracker(default_limit_usd="1.00")
    tracker.record_cost("t-1", "0.10")
    status = tracker.record_cost("t-1", Decimal("0.20"))
    assert status.spent_usd == Decimal("0.30")
    assert status.remaining_usd == Decimal("0.70")
    assert status.record_count == 2
    assert tracker.get_spent("t-1") == Decimal("0.30")

    with pytest.raises(TypeError):
        tracker.record_cost("t-1", 0.1)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        tracker.record_cost("t-1", True)
    for bad in ("-0.01", Decimal("NaN"), Decimal("Infinity")):
        with pytest.raises(ValueError):
            tracker.record_cost("t-1", bad)


def test_threshold_warnings_fire_once_at_80_and_95_percent() -> None:
    events: list[BudgetThresholdEvent] = []
    tracker = CostTracker()
    tracker.register_task("t-warn", max_usd="1.00", warning_callback=events.append)

    s1 = tracker.record_cost("t-warn", "0.79")
    assert events == []
    assert s1.warnings_emitted == ()

    s2 = tracker.record_cost("t-warn", "0.01")
    assert [(e.pct, e.spent_usd) for e in events] == [(80, Decimal("0.80"))]
    assert s2.warnings_emitted == (80,)

    tracker.record_cost("t-warn", "0.05")
    assert len(events) == 1

    s4 = tracker.record_cost("t-warn", "0.10")
    assert [e.pct for e in events] == list(BUDGET_THRESHOLDS)
    assert s4.warnings_emitted == BUDGET_THRESHOLDS


def test_budget_exceeded_error_and_record_usage() -> None:
    tracker = CostTracker(default_limit_usd="0.50")
    usage = make_usage_record(task_id="t-over", cost_usd=Decimal("0.49"))
    s1 = tracker.record_usage(usage, raise_on_exceeded=True)
    assert not s1.exceeded
    assert not tracker.is_exceeded("t-over")

    with pytest.raises(BudgetExceededError) as exc_info:
        tracker.record_cost("t-over", "0.01", raise_on_exceeded=True)

    err = exc_info.value
    assert err.code == ErrorCode.QUOTA_EXCEEDED
    assert err.http_status == 402
    assert err.details["spent_usd"] == "0.50"
    assert err.details["limit_usd"] == "0.50"
    assert tracker.is_exceeded("t-over")
    with pytest.raises(BudgetExceededError):
        tracker.check_budget("t-over")


def test_zero_limit_unknown_and_clear_reset() -> None:
    tracker = CostTracker(default_limit_usd="2.00")
    unknown = tracker.get_status("missing")
    assert unknown.spent_usd == Decimal("0")
    assert unknown.limit_usd == Decimal("2.00")
    assert not unknown.exceeded

    tracker.register_task("t-zero", max_usd="0")
    assert tracker.get_status("t-zero").pct_used == Decimal("100")
    assert tracker.is_exceeded("t-zero")

    tracker.clear_task("t-zero")
    assert tracker.get_spent("t-zero") == Decimal("0")
    tracker.record_cost("t-a", "0.10")
    tracker.reset()
    assert tracker.get_spent("t-a") == Decimal("0")


def test_thread_safe_concurrent_updates() -> None:
    events: list[BudgetThresholdEvent] = []
    tracker = CostTracker()
    tracker.register_task("t-conc", max_usd="0.50", warning_callback=events.append)

    def worker() -> None:
        for _ in range(50):
            tracker.record_cost("t-conc", "0.001")

    with ThreadPoolExecutor(max_workers=10) as pool:
        for fut in [pool.submit(worker) for _ in range(10)]:
            fut.result()

    status = tracker.get_status("t-conc")
    assert status.spent_usd == Decimal("0.500")
    assert status.record_count == 500
    assert status.exceeded
    assert [e.pct for e in events] == [80, 95]
