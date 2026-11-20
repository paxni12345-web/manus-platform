"""Async repository for append-only metered cost and token usage accounting.

Callers: UsageSink adapter, Cost Guard tracker, /v1/usage endpoint, and UnitOfWork.
Constraints: Uses exact Decimal arithmetic without float rounding on PG and SQLite.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, cast

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from packages.contracts.common import TaskId, UserId, new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.usage import CostBreakdown, UsageKind, UsageRecord
from packages.db.models import UsageLedgerModel
from packages.db.repositories.base import BaseRepo, ensure_utc, is_postgresql


class UsageRepository(BaseRepo[UsageLedgerModel]):
    """Append-only repository recording and summing exact USD usage entries."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, UsageLedgerModel)

    async def record(
        self,
        *,
        user_id: str,
        task_id: str,
        amount_usd: Decimal,
        kind: UsageKind = UsageKind.llm,
        model: str | None = None,
        tool: str | None = None,
        tokens_in: int = 0,
        tokens_out: int = 0,
        cache_read_tokens: int = 0,
        cache_write_tokens: int = 0,
        created_at: datetime | None = None,
        entry_id: str | None = None,
    ) -> UsageLedgerModel:
        """Insert a validated append-only usage ledger entry."""
        if isinstance(cast(object, amount_usd), bool | float) or amount_usd < Decimal(
            "0"
        ):
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "amount_usd must be a non-negative Decimal",
            )
        if min(tokens_in, tokens_out, cache_read_tokens, cache_write_tokens) < 0:
            raise AppError(
                ErrorCode.VALIDATION_ERROR, "Token counts must be non-negative"
            )
        entry = UsageLedgerModel(
            id=entry_id or new_ulid(),
            user_id=user_id,
            task_id=task_id,
            kind=kind.value,
            model=model,
            tool=tool,
            amount_usd=amount_usd,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cache_read_tokens=cache_read_tokens,
            cache_write_tokens=cache_write_tokens,
            created_at=created_at or utc_now(),
        )
        return await self.add(entry)

    async def record_usage(self, record: UsageRecord) -> None:
        """Implement contracts.tool.UsageSink.record_usage via Dependency Inversion."""
        await self.record(
            user_id=record.user_id,
            task_id=record.task_id,
            amount_usd=record.cost_usd,
            kind=record.kind,
            model=record.model,
            tool=record.tool,
            tokens_in=record.tokens_in,
            tokens_out=record.tokens_out,
            cache_read_tokens=record.cache_read_tokens,
            cache_write_tokens=record.cache_write_tokens,
            created_at=record.created_at,
            entry_id=record.id,
        )

    async def _sum_decimal(self, *criteria: ColumnElement[bool]) -> Decimal:
        """Compute exact Decimal USD sum without IEEE-754 float drift on SQLite."""
        if is_postgresql(self.session):
            stmt = select(
                func.coalesce(func.sum(UsageLedgerModel.amount_usd), Decimal("0"))
            ).where(*criteria)
            total = await self.session.scalar(stmt)
            if total is None:
                return Decimal("0")
            return total if isinstance(total, Decimal) else Decimal(str(total))

        stmt = select(UsageLedgerModel.amount_usd).where(*criteria)
        values = (await self.session.scalars(stmt)).all()
        acc = Decimal("0")
        for val in values:
            if val is not None:
                acc += val if isinstance(val, Decimal) else Decimal(str(val))
        return acc

    async def sum_month(
        self,
        user_id: str,
        *,
        year: int | None = None,
        month: int | None = None,
        now: datetime | None = None,
    ) -> Decimal:
        """Sum exact USD spend for user_id within the UTC calendar month."""
        ref = ensure_utc(now) if now is not None else utc_now()
        target_year = year if year is not None else ref.year
        target_month = month if month is not None else ref.month
        if target_month < 1 or target_month > 12:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                f"month must be between 1 and 12, got {target_month}",
            )

        month_start = datetime(target_year, target_month, 1, tzinfo=UTC)
        month_end = (
            datetime(target_year + 1, 1, 1, tzinfo=UTC)
            if target_month == 12
            else datetime(target_year, target_month + 1, 1, tzinfo=UTC)
        )
        return await self._sum_decimal(
            UsageLedgerModel.user_id == user_id,
            UsageLedgerModel.created_at >= month_start,
            UsageLedgerModel.created_at < month_end,
        )

    async def sum_task(self, task_id: str) -> Decimal:
        """Sum exact USD spend recorded for a single task."""
        return await self._sum_decimal(UsageLedgerModel.task_id == task_id)

    async def list_by_task(self, task_id: str) -> list[UsageLedgerModel]:
        """List all metered usage ledger entries for task_id chronologically."""
        stmt = (
            select(UsageLedgerModel)
            .where(UsageLedgerModel.task_id == task_id)
            .order_by(UsageLedgerModel.created_at.asc(), UsageLedgerModel.id.asc())
        )
        return list((await self.session.scalars(stmt)).all())

    async def breakdown_task(self, task_id: str) -> CostBreakdown:
        """Aggregate per-model, per-tool, and token usage totals for a task."""
        rows = await self.list_by_task(task_id)
        records = [_to_contract_record(row) for row in rows]
        return CostBreakdown.from_records(records)


def _to_contract_record(row: UsageLedgerModel) -> UsageRecord:
    cost: Any = row.amount_usd
    normalized_cost = cost if isinstance(cost, Decimal) else Decimal(str(cost))
    return UsageRecord(
        id=row.id,
        user_id=UserId(row.user_id),
        task_id=TaskId(row.task_id),
        kind=UsageKind(row.kind),
        model=row.model,
        tool=row.tool,
        tokens_in=row.tokens_in,
        tokens_out=row.tokens_out,
        cache_read_tokens=row.cache_read_tokens,
        cache_write_tokens=row.cache_write_tokens,
        cost_usd=normalized_cost,
        created_at=ensure_utc(row.created_at),
    )


__all__ = ["UsageRepository"]
