"""Async repository for persisting and comparing cost estimates vs actuals.

Callers: API cost_estimates router and UnitOfWork.
Constraints: Enforces owner IDOR checks on all task/estimate lookups.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid
from packages.contracts.errors import AppError, ErrorCode
from packages.db.models.cost_estimate import CostEstimateModel
from packages.db.repositories.base import BaseRepo


class CostEstimateRepository(BaseRepo[CostEstimateModel]):
    """Repository managing cost_estimates records with owner IDOR enforcement."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, CostEstimateModel)

    async def save_estimate(
        self,
        *,
        user_id: str,
        min_usd: Decimal,
        likely_usd: Decimal,
        max_usd: Decimal,
        drivers: Sequence[dict[str, Any]] = (),
        task_id: str | None = None,
        actual_usd: Decimal | None = None,
        estimate_id: str | None = None,
    ) -> CostEstimateModel:
        """Persist a new CostEstimateModel row."""
        row = CostEstimateModel(
            id=estimate_id or new_ulid(),
            user_id=user_id,
            task_id=task_id,
            min_usd=min_usd,
            likely_usd=likely_usd,
            max_usd=max_usd,
            actual_usd=actual_usd,
            drivers=list(drivers),
        )
        return await self.add(row)

    async def get_for_task(
        self,
        task_id: str,
        *,
        user_id: str,
    ) -> CostEstimateModel | None:
        """Return latest estimate for task_id, enforcing owner IDOR check."""
        stmt = (
            select(CostEstimateModel)
            .where(CostEstimateModel.task_id == task_id)
            .order_by(CostEstimateModel.created_at.desc())
            .limit(1)
        )
        row = await self.session.scalar(stmt)
        if row is None:
            return None
        if row.user_id != user_id:
            raise AppError(ErrorCode.NOT_FOUND_TASK, "Cost estimate not found")
        return row

    async def record_actual(
        self,
        task_id: str,
        *,
        user_id: str,
        actual_usd: Decimal,
    ) -> CostEstimateModel | None:
        """Update actual_usd for an owner's task cost estimate."""
        row = await self.get_for_task(task_id, user_id=user_id)
        if row is None:
            return None
        row.actual_usd = actual_usd
        await self.session.flush()
        return row


__all__ = ["CostEstimateRepository"]
