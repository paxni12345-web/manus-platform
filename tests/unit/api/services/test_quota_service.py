"""Unit tests for QuotaService: monthly USD limits, concurrency, uploads, and reset."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal

import pytest

from apps.api.services.quota_service import QuotaService
from packages.contracts.errors import AppError, ErrorCode


@dataclass
class FakeUser:
    id: str
    plan_id: str = "free"


class FakeQuotaUoW:
    def __init__(
        self,
        *,
        plan_id: str = "free",
        month_spend: dict[tuple[int, int], Decimal] | None = None,
        active_tasks: int = 0,
    ) -> None:
        self._user = FakeUser(id="usr_01", plan_id=plan_id)
        self._spend = month_spend or {}
        self.active_tasks = active_tasks
        self.users = self
        self.usage = self
        self.tasks = self

    async def get(self, user_id: str) -> FakeUser | None:
        return self._user if user_id == self._user.id else None

    async def sum_month(
        self,
        user_id: str,
        *,
        year: int | None = None,
        month: int | None = None,
        now: datetime | None = None,
    ) -> Decimal:
        _ = user_id
        ref = now or datetime.now(UTC)
        y = year if year is not None else ref.year
        m = month if month is not None else ref.month
        return self._spend.get((y, m), Decimal("0"))

    async def count_active_by_user(self, user_id: str) -> int:
        _ = user_id
        return self.active_tasks


@pytest.mark.asyncio
async def test_monthly_budget_exceeded_and_automatic_new_month_reset() -> None:
    nov = datetime(2026, 11, 20, 12, 0, tzinfo=UTC)
    dec = datetime(2026, 12, 1, 0, 5, tzinfo=UTC)
    uow = FakeQuotaUoW(
        plan_id="free",
        month_spend={(2026, 11): Decimal("4.50"), (2026, 12): Decimal("0.00")},
        active_tasks=1,
    )
    svc = QuotaService()

    # $4.50 + $1.00 = $5.50 > $5.00 free tier monthly cap -> QUOTA_EXCEEDED (402).
    with pytest.raises(AppError) as exc_info:
        await svc.check_can_start_task(
            uow,
            user_id="usr_01",
            requested_budget_usd=Decimal("1.00"),
            now=nov,
        )
    assert exc_info.value.code == ErrorCode.QUOTA_EXCEEDED
    assert exc_info.value.http_status == 402

    # Smaller $0.40 task fits inside remaining $0.50 in November.
    state_nov = await svc.check_can_start_task(
        uow,
        user_id="usr_01",
        requested_budget_usd=Decimal("0.40"),
        now=nov,
    )
    assert state_nov.remaining_usd == Decimal("0.50")

    # Advancing to December 1st resets monthly spend to $0.00.
    state_dec = await svc.check_can_start_task(
        uow,
        user_id="usr_01",
        requested_budget_usd=Decimal("1.00"),
        now=dec,
    )
    assert state_dec.monthly_used_usd == Decimal("0.00")
    assert state_dec.remaining_usd == Decimal("5.00")


@pytest.mark.asyncio
async def test_concurrent_task_limit_and_upload_size_enforcement() -> None:
    uow = FakeQuotaUoW(plan_id="free", active_tasks=2)
    svc = QuotaService()

    with pytest.raises(AppError) as exc_info:
        await svc.check_can_start_task(uow, user_id="usr_01")
    assert exc_info.value.code == ErrorCode.QUOTA_CONCURRENT_LIMIT
    assert exc_info.value.http_status == 429

    # Pro plan allows up to 5 concurrent tasks.
    state_pro = await svc.check_can_start_task(
        uow, user_id="usr_01", plan_id="pro", requested_budget_usd=Decimal("2.00")
    )
    assert state_pro.max_concurrent_tasks == 5

    # Free upload limit is 10 MiB; 15 MiB raises QUOTA_EXCEEDED.
    svc.check_upload_size(5 * 1024 * 1024, plan_id="free")
    with pytest.raises(AppError) as up_err:
        svc.check_upload_size(15 * 1024 * 1024, plan_id="free")
    assert up_err.value.code == ErrorCode.QUOTA_EXCEEDED
