"""Unit tests for internal chargeback reconciliation against metering."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from packages.enterprise.governance import ChargebackCalculator, MeteringEvent


def test_chargeback_totals_match_metering_events() -> None:
    t0 = datetime(2026, 5, 1, 0, 0, tzinfo=UTC)
    t1 = datetime(2026, 5, 31, 23, 59, tzinfo=UTC)
    events = [
        MeteringEvent(
            event_id="m1",
            org_id="org-1",
            team_id="eng",
            cost_center="CC-100",
            amount_usd=Decimal("12.34"),
            tokens=1000,
            timestamp=datetime(2026, 5, 5, tzinfo=UTC),
        ),
        MeteringEvent(
            event_id="m2",
            org_id="org-1",
            team_id="eng",
            cost_center="CC-100",
            amount_usd=Decimal("7.66"),
            tokens=500,
            timestamp=datetime(2026, 5, 6, tzinfo=UTC),
        ),
        MeteringEvent(
            event_id="m3",
            org_id="org-1",
            team_id="data",
            cost_center="CC-200",
            amount_usd=Decimal("30.00"),
            tokens=3000,
            timestamp=datetime(2026, 5, 7, tzinfo=UTC),
        ),
        MeteringEvent(
            event_id="m4-outside",
            org_id="org-1",
            team_id="eng",
            cost_center="CC-100",
            amount_usd=Decimal("99.99"),
            tokens=9999,
            timestamp=datetime(2026, 6, 1, tzinfo=UTC),
        ),
    ]

    report = ChargebackCalculator().generate_report(
        "org-1", events, period_start=t0, period_end=t1
    )
    assert report.grand_total_usd == Decimal("50.00")
    assert report.total_tokens == 4500
    assert sum(line.total_usd for line in report.lines) == report.grand_total_usd
    assert len(report.lines) == 2
