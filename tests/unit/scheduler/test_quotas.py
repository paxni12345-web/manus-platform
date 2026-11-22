"""Unit tests for per-plan schedule quotas and minimum interval checks."""

from __future__ import annotations

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.schedule import ScheduleKind
from packages.scheduler.quotas import enforce_schedule_quota


def test_enforce_schedule_quota_rejects_over_count_and_too_frequent() -> None:
    enforce_schedule_quota(
        plan_id="free", current_count=0, kind=ScheduleKind.interval, expr="5m"
    )

    with pytest.raises(AppError) as exc_cnt:
        enforce_schedule_quota(
            plan_id="free", current_count=5, kind=ScheduleKind.interval, expr="5m"
        )
    assert exc_cnt.value.code == ErrorCode.SCHEDULE_QUOTA_EXCEEDED

    with pytest.raises(AppError) as exc_freq:
        enforce_schedule_quota(
            plan_id="free", current_count=0, kind=ScheduleKind.interval, expr="30s"
        )
    assert exc_freq.value.code == ErrorCode.SCHEDULE_QUOTA_EXCEEDED
