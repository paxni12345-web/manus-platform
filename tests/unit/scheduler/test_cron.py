"""Unit tests for 5-field cron/interval/once parser with IANA TZ and DST."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.schedule import ScheduleKind
from packages.scheduler.cron import next_runs


def test_cron_next_runs_and_dst_handling() -> None:
    # 2026-03-08 is US/Eastern spring forward (02:00 -> 03:00 skipped)
    after = datetime(2026, 3, 8, 6, 30, tzinfo=UTC)  # 01:30 EST
    runs = next_runs(
        kind=ScheduleKind.cron,
        expr="30 2 * * *",
        timezone="America/New_York",
        after=after,
        count=2,
    )
    assert len(runs) == 2
    # 2026-03-08 02:30 does not exist in America/New_York, so first run is March 9!
    assert runs[0] == datetime(2026, 3, 9, 6, 30, tzinfo=UTC)

    interval_runs = next_runs(
        kind=ScheduleKind.interval, expr="5m", after=after, count=2
    )
    assert (interval_runs[1] - interval_runs[0]).total_seconds() == 300


def test_cron_rejects_malformed_expression_and_unknown_tz() -> None:
    with pytest.raises(AppError) as exc_expr:
        next_runs(kind=ScheduleKind.cron, expr="invalid cron", count=1)
    assert exc_expr.value.code == ErrorCode.SCHEDULE_INVALID_EXPR

    with pytest.raises(AppError) as exc_tz:
        next_runs(
            kind=ScheduleKind.cron, expr="0 * * * *", timezone="Mars/Base", count=1
        )
    assert exc_tz.value.code == ErrorCode.SCHEDULE_INVALID_EXPR
