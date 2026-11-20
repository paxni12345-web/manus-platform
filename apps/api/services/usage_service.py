"""Usage ledger aggregation service supporting date ranges and IANA timezones.

Callers: apps.api.routers.usage, billing analytics, and service unit tests.
Constraints: Uses exact Decimal summation and ZoneInfo timezone conversion.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from apps.api.services.quota_service import QuotaService
from packages.contracts.api import UsageResponse
from packages.contracts.common import TaskId, UserId
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.usage import CostBreakdown, QuotaState, UsageKind, UsageRecord
from packages.db.models import UsageLedgerModel
from packages.db.repositories.base import ensure_utc


@dataclass(frozen=True, slots=True)
class DailyUsageBucket:
    """Aggregated spend and token usage for one calendar day in caller timezone."""

    date: str
    total_usd: Decimal
    tokens_in: int
    tokens_out: int
    entry_count: int


@dataclass(frozen=True, slots=True)
class UsageReport:
    """Detailed usage summary combining quota, breakdown, and daily buckets."""

    quota: QuotaState
    breakdown: CostBreakdown
    daily: list[DailyUsageBucket]
    records: list[UsageRecord]


def resolve_timezone(tz_name: str | None) -> ZoneInfo:
    """Resolve an IANA timezone name into ZoneInfo, or raise VALIDATION_ERROR."""
    clean = (tz_name or "UTC").strip() or "UTC"
    try:
        return ZoneInfo(clean)
    except (ZoneInfoNotFoundError, KeyError, ValueError) as exc:
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            f"Unsupported timezone: {clean!r}",
        ) from exc


def normalize_bound(dt: datetime | None, tz: ZoneInfo) -> datetime | None:
    """Convert a naive (interpreted in `tz`) or aware datetime into UTC."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=tz).astimezone(UTC)
    return dt.astimezone(UTC)


def row_to_usage_record(row: Any) -> UsageRecord:
    """Convert an ORM UsageLedgerModel or UsageRecord into a contract UsageRecord."""
    if isinstance(row, UsageRecord):
        return row
    raw_cost = getattr(row, "amount_usd", getattr(row, "cost_usd", Decimal("0")))
    cost = raw_cost if isinstance(raw_cost, Decimal) else Decimal(str(raw_cost))
    created = getattr(row, "created_at", None)
    return UsageRecord(
        id=str(row.id) if getattr(row, "id", None) is not None else None,
        user_id=UserId(str(row.user_id)),
        task_id=TaskId(str(row.task_id)),
        kind=UsageKind(str(getattr(row, "kind", "llm"))),
        model=getattr(row, "model", None),
        tool=getattr(row, "tool", None),
        tokens_in=int(getattr(row, "tokens_in", 0)),
        tokens_out=int(getattr(row, "tokens_out", 0)),
        cache_read_tokens=int(getattr(row, "cache_read_tokens", 0)),
        cache_write_tokens=int(getattr(row, "cache_write_tokens", 0)),
        cost_usd=cost,
        created_at=ensure_utc(created) if isinstance(created, datetime) else None,
    )


def aggregate_daily_buckets(
    records: Sequence[UsageRecord], *, tz_name: str = "UTC"
) -> list[DailyUsageBucket]:
    """Group UsageRecords into chronological local-date buckets for `tz_name`."""
    tz = resolve_timezone(tz_name)
    totals: dict[str, tuple[Decimal, int, int, int]] = {}
    for rec in records:
        ts = ensure_utc(rec.created_at) if rec.created_at else datetime.now(UTC)
        day_key = ts.astimezone(tz).strftime("%Y-%m-%d")
        usd, tin, tout, cnt = totals.get(day_key, (Decimal("0"), 0, 0, 0))
        totals[day_key] = (
            usd + rec.cost_usd,
            tin + rec.tokens_in,
            tout + rec.tokens_out,
            cnt + 1,
        )
    return [
        DailyUsageBucket(
            date=day,
            total_usd=vals[0],
            tokens_in=vals[1],
            tokens_out=vals[2],
            entry_count=vals[3],
        )
        for day, vals in sorted(totals.items())
    ]


class UsageService:
    """Loads metered usage entries from UnitOfWork and builds breakdowns."""

    def __init__(self, quota_service: QuotaService | None = None) -> None:
        self._quota = quota_service or QuotaService()

    async def list_user_records(
        self,
        uow: Any,
        *,
        user_id: str,
        start_at: datetime | None = None,
        end_at: datetime | None = None,
        task_id: str | None = None,
        tz: str = "UTC",
    ) -> list[UsageRecord]:
        """Fetch and filter usage records for `user_id` within `[start_at, end_at)`."""
        zone = resolve_timezone(tz)
        utc_start = normalize_bound(start_at, zone)
        utc_end = normalize_bound(end_at, zone)
        if utc_start and utc_end and utc_end < utc_start:
            raise AppError(
                ErrorCode.VALIDATION_ERROR, "end_at must not be earlier than start_at."
            )

        rows: Sequence[Any] = ()
        usage_repo = getattr(uow, "usage", None)
        if usage_repo is not None:
            if hasattr(usage_repo, "list_by_user"):
                rows = await usage_repo.list_by_user(user_id)
            elif hasattr(usage_repo, "list"):
                criteria = [UsageLedgerModel.user_id == user_id]
                if task_id:
                    criteria.append(UsageLedgerModel.task_id == task_id)
                if utc_start:
                    criteria.append(UsageLedgerModel.created_at >= utc_start)
                if utc_end:
                    criteria.append(UsageLedgerModel.created_at < utc_end)
                rows = await usage_repo.list(
                    *criteria,
                    order_by=(
                        UsageLedgerModel.created_at.asc(),
                        UsageLedgerModel.id.asc(),
                    ),
                )

        records = [row_to_usage_record(r) for r in rows]
        filtered: list[UsageRecord] = []
        for rec in records:
            if rec.user_id != user_id:
                continue
            if task_id and rec.task_id != task_id:
                continue
            ts = ensure_utc(rec.created_at) if rec.created_at else None
            if utc_start and (ts is None or ts < utc_start):
                continue
            if utc_end and (ts is None or ts >= utc_end):
                continue
            filtered.append(rec)
        return filtered

    async def build_report(
        self,
        uow: Any,
        *,
        user_id: str,
        plan_id: str | None = None,
        start_at: datetime | None = None,
        end_at: datetime | None = None,
        task_id: str | None = None,
        tz: str = "UTC",
        now: datetime | None = None,
    ) -> UsageReport:
        """Assemble full UsageReport (quota, cost breakdown, and daily buckets)."""
        records = await self.list_user_records(
            uow,
            user_id=user_id,
            start_at=start_at,
            end_at=end_at,
            task_id=task_id,
            tz=tz,
        )
        quota = await self._quota.get_quota_state(
            uow, user_id=user_id, plan_id=plan_id, now=now
        )
        breakdown = CostBreakdown.from_records(records)
        daily = aggregate_daily_buckets(records, tz_name=tz)
        return UsageReport(
            quota=quota, breakdown=breakdown, daily=daily, records=records
        )

    async def get_usage_response(
        self,
        uow: Any,
        *,
        user_id: str,
        plan_id: str | None = None,
        start_at: datetime | None = None,
        end_at: datetime | None = None,
        task_id: str | None = None,
        tz: str = "UTC",
        now: datetime | None = None,
    ) -> UsageResponse:
        """Return API UsageResponse (QuotaState + CostBreakdown) for GET /v1/usage."""
        report = await self.build_report(
            uow,
            user_id=user_id,
            plan_id=plan_id,
            start_at=start_at,
            end_at=end_at,
            task_id=task_id,
            tz=tz,
            now=now,
        )
        return UsageResponse(quota=report.quota, breakdown=report.breakdown)


__all__ = [
    "DailyUsageBucket",
    "UsageReport",
    "UsageService",
    "aggregate_daily_buckets",
    "normalize_bound",
    "resolve_timezone",
    "row_to_usage_record",
]
