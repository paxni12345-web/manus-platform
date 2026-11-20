"""Async repository for task execution steps and idempotency deduplication.

Callers: agent_core step runner, crash recovery idempotency checks, trace API.
Constraints: Enforces seq >= 1 and returns existing step on duplicate idempotency_key.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, cast

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.step import StepStatus
from packages.db.models import StepModel
from packages.db.repositories.base import BaseRepo, cursor_rowcount


class StepRepository(BaseRepo[StepModel]):
    """Repository managing persisted task steps and idempotency keys."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, StepModel)

    async def get_by_idempotency_key(
        self, task_id: str, idempotency_key: str
    ) -> StepModel | None:
        """Return an existing step matching (task_id, idempotency_key), if any."""
        stmt = select(StepModel).where(
            StepModel.task_id == task_id,
            StepModel.idempotency_key == idempotency_key,
        )
        return await self.session.scalar(stmt)

    async def create(
        self,
        *,
        task_id: str,
        seq: int,
        tool: str,
        args: dict[str, Any] | None = None,
        parent_step_id: str | None = None,
        idempotency_key: str | None = None,
        status: StepStatus = StepStatus.pending,
        step_id: str | None = None,
    ) -> StepModel:
        """Create a step or return the existing row if idempotency_key matches."""
        if seq < 1:
            raise AppError(ErrorCode.VALIDATION_ERROR, "Step seq must be >= 1")
        sid = step_id or new_ulid()
        if parent_step_id is not None and parent_step_id == sid:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "Step cannot reference itself as parent_step_id",
            )

        if idempotency_key is not None:
            existing = await self.get_by_idempotency_key(task_id, idempotency_key)
            if existing is not None:
                return existing

        step = StepModel(
            id=sid,
            task_id=task_id,
            parent_step_id=parent_step_id,
            seq=seq,
            idempotency_key=idempotency_key,
            tool=tool,
            args=dict(args or {}),
            status=status.value,
        )
        try:
            async with self.session.begin_nested():
                self.session.add(step)
                await self.session.flush()
            return step
        except IntegrityError as exc:
            if idempotency_key is not None:
                raced = await self.get_by_idempotency_key(task_id, idempotency_key)
                if raced is not None:
                    return raced
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                f"Conflicting step creation for task {task_id!r}, seq={seq}",
            ) from exc

    async def finish(
        self,
        step_id: str,
        *,
        status: StepStatus = StepStatus.completed,
        result_ref: str | None = None,
        duration_ms: int | None = None,
        tokens_in: int = 0,
        tokens_out: int = 0,
        cost_usd: Decimal = Decimal("0"),
    ) -> StepModel:
        """Record terminal status, latency, token counts, and Decimal USD cost."""
        if isinstance(cast(object, cost_usd), bool | float) or cost_usd < Decimal("0"):
            raise AppError(
                ErrorCode.VALIDATION_ERROR, "cost_usd must be a non-negative Decimal"
            )
        if (
            tokens_in < 0
            or tokens_out < 0
            or (duration_ms is not None and duration_ms < 0)
        ):
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "tokens_in, tokens_out, and duration_ms must be non-negative",
            )

        stmt = (
            update(StepModel)
            .where(StepModel.id == step_id)
            .values(
                status=status.value,
                result_ref=result_ref,
                duration_ms=duration_ms,
                tokens_in=tokens_in,
                tokens_out=tokens_out,
                cost_usd=cost_usd,
            )
            .execution_options(synchronize_session=False)
        )
        result = await self.session.execute(stmt)
        if not cursor_rowcount(result):
            raise AppError(ErrorCode.VALIDATION_ERROR, f"Step {step_id!r} not found")

        updated = await self.session.scalar(
            select(StepModel)
            .where(StepModel.id == step_id)
            .execution_options(populate_existing=True)
        )
        if updated is None:
            raise AppError(ErrorCode.INTERNAL_ERROR, f"Step {step_id!r} vanished")
        return updated

    async def list_by_task(self, task_id: str) -> list[StepModel]:
        """List all persisted execution steps for task_id ordered by seq."""
        stmt = (
            select(StepModel)
            .where(StepModel.task_id == task_id)
            .order_by(StepModel.seq.asc())
        )
        return list((await self.session.scalars(stmt)).all())


__all__ = ["StepRepository"]
