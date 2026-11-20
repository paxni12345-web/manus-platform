"""Unit tests for UsageService: date range filtering and IANA timezone bucketing."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import pytest

from apps.api.services.usage_service import UsageService
from packages.contracts.common import TaskId, UserId
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.usage import UsageKind, UsageRecord


class FakeUsageUoW:
    def __init__(self, records: list[UsageRecord]) -> None:
        self._records = records
        self.usage = self
        self.tasks = self
        self.users = self

    async def list_by_user(self, user_id: str) -> list[UsageRecord]:
        return [r for r in self._records if r.user_id == user_id]

    async def sum_month(
        self,
        user_id: str,
        *,
        year: int | None = None,
        month: int | None = None,
        now: datetime | None = None,
    ) -> Decimal:
        _ = (year, month, now)
        return sum(
            (r.cost_usd for r in self._records if r.user_id == user_id), Decimal("0")
        )

    async def count_active_by_user(self, user_id: str) -> int:
        _ = user_id
        return 1

    async def get(self, user_id: str) -> Any:
        _ = user_id
        return None


@pytest.mark.asyncio
async def test_usage_timezone_daily_buckets_and_date_range_filtering() -> None:
    # 2026-11-14 20:30 UTC is 2026-11-15 03:30 in Asia/Bangkok (+07:00).
    rec1 = UsageRecord(
        id="u_1",
        user_id=UserId("usr_01"),
        task_id=TaskId("tsk_01"),
        kind=UsageKind.llm,
        model="claude-sonnet-4-6",
        tokens_in=1000,
        tokens_out=500,
        cost_usd=Decimal("0.125000"),
        created_at=datetime(2026, 11, 14, 20, 30, tzinfo=UTC),
    )
    # 2026-11-15 05:00 UTC is 2026-11-15 12:00 in Asia/Bangkok (+07:00).
    rec2 = UsageRecord(
        id="u_2",
        user_id=UserId("usr_01"),
        task_id=TaskId("tsk_01"),
        kind=UsageKind.tool,
        tool="web_search",
        tokens_in=0,
        tokens_out=0,
        cost_usd=Decimal("0.015000"),
        created_at=datetime(2026, 11, 15, 5, 0, tzinfo=UTC),
    )
    uow = FakeUsageUoW([rec1, rec2])
    svc = UsageService()

    # In UTC, rec1 and rec2 fall on two different dates (Nov 14 and Nov 15).
    utc_report = await svc.build_report(uow, user_id="usr_01", tz="UTC")
    assert [b.date for b in utc_report.daily] == ["2026-11-14", "2026-11-15"]
    assert utc_report.breakdown.total_usd == Decimal("0.140000")

    # In Asia/Bangkok (+07:00), both fall on 2026-11-15.
    bkk_report = await svc.build_report(uow, user_id="usr_01", tz="Asia/Bangkok")
    assert len(bkk_report.daily) == 1
    assert bkk_report.daily[0].date == "2026-11-15"
    assert bkk_report.daily[0].total_usd == Decimal("0.140000")
    assert bkk_report.daily[0].tokens_in == 1000
    assert bkk_report.daily[0].tokens_out == 500

    # Filtering by naive start_at in Asia/Bangkok (10:00 BKK = 03:00 UTC) keeps rec2.
    filtered = await svc.build_report(
        uow,
        user_id="usr_01",
        start_at=datetime(2026, 11, 15, 10, 0),
        tz="Asia/Bangkok",
    )
    assert len(filtered.records) == 1
    assert filtered.breakdown.total_usd == Decimal("0.015000")


@pytest.mark.asyncio
async def test_invalid_timezone_and_inverted_date_range_rejected() -> None:
    uow = FakeUsageUoW([])
    svc = UsageService()

    with pytest.raises(AppError) as tz_err:
        await svc.build_report(uow, user_id="usr_01", tz="Invalid/Timezone")
    assert tz_err.value.code == ErrorCode.VALIDATION_ERROR

    with pytest.raises(AppError) as range_err:
        await svc.build_report(
            uow,
            user_id="usr_01",
            start_at=datetime(2026, 11, 15, tzinfo=UTC),
            end_at=datetime(2026, 11, 14, tzinfo=UTC),
        )
    assert range_err.value.code == ErrorCode.VALIDATION_ERROR
