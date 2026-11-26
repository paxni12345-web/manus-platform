"""Unit tests for periodic revenue recognition schedule."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from packages.billing.revenue_recognition import build_revenue_schedule


def test_schedule_sum_matches_total_amount_even_with_rounding() -> None:
    schedule = build_revenue_schedule(
        contract_id="c-100",
        total_amount=Decimal("100.00"),
        periods=3,
        start_date=date(2026, 1, 15),
    )
    assert len(schedule.entries) == 3
    assert [e.period_label for e in schedule.entries] == [
        "2026-01",
        "2026-02",
        "2026-03",
    ]
    assert schedule.total_recognized == Decimal("100.00")
    assert schedule.entries[-1].deferred_remaining == Decimal("0.00")
