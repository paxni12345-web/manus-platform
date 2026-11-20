"""Async repository for versioned agent execution checkpoints and pruning.

Callers: agent_core checkpointer, worker crash recovery resume, UnitOfWork.
Constraints: Composite PK (task_id, step_seq) upsert and bounded retention pruning.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.checkpoint import CURRENT_STATE_VERSION
from packages.contracts.common import utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.db.models import CheckpointModel
from packages.db.repositories.base import BaseRepo, cursor_rowcount


class CheckpointRepository(BaseRepo[CheckpointModel]):
    """Repository managing idempotent step checkpoints and history pruning."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, CheckpointModel)

    async def save(
        self,
        *,
        task_id: str,
        step_seq: int,
        state: dict[str, Any],
        state_version: int = CURRENT_STATE_VERSION,
    ) -> CheckpointModel:
        """Upsert a serialized agent state snapshot for (task_id, step_seq)."""
        if step_seq < 0 or state_version < 1:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "step_seq must be >= 0 and state_version must be >= 1",
            )

        existing = await self.load_by_seq(task_id, step_seq)
        if existing is not None:
            existing.state = dict(state)
            existing.state_version = state_version
            existing.created_at = utc_now()
            await self.session.flush()
            return existing

        checkpoint = CheckpointModel(
            task_id=task_id,
            step_seq=step_seq,
            state_version=state_version,
            state=dict(state),
            created_at=utc_now(),
        )
        try:
            async with self.session.begin_nested():
                self.session.add(checkpoint)
                await self.session.flush()
            return checkpoint
        except IntegrityError as exc:
            raced = await self.load_by_seq(task_id, step_seq)
            if raced is None:
                raise AppError(
                    ErrorCode.INTERNAL_ERROR,
                    f"Failed to save checkpoint ({task_id!r}, {step_seq})",
                ) from exc
            raced.state = dict(state)
            raced.state_version = state_version
            raced.created_at = utc_now()
            await self.session.flush()
            return raced

    async def load_by_seq(self, task_id: str, step_seq: int) -> CheckpointModel | None:
        """Load the checkpoint matching an exact (task_id, step_seq) pair."""
        return await self.session.get(CheckpointModel, (task_id, step_seq))

    async def load_latest(self, task_id: str) -> CheckpointModel | None:
        """Load the highest step_seq checkpoint saved for task_id."""
        stmt = (
            select(CheckpointModel)
            .where(CheckpointModel.task_id == task_id)
            .order_by(CheckpointModel.step_seq.desc())
            .limit(1)
        )
        return await self.session.scalar(stmt)

    async def prune(self, task_id: str, *, keep_last: int = 5) -> int:
        """Delete older checkpoints for task_id while retaining the latest keep_last."""
        if keep_last < 0:
            raise AppError(ErrorCode.VALIDATION_ERROR, "keep_last must be >= 0")

        if keep_last == 0:
            stmt = delete(CheckpointModel).where(CheckpointModel.task_id == task_id)
            result = await self.session.execute(stmt)
            return cursor_rowcount(result)

        keep_subq = (
            select(CheckpointModel.step_seq)
            .where(CheckpointModel.task_id == task_id)
            .order_by(CheckpointModel.step_seq.desc())
            .limit(keep_last)
        )
        stmt = delete(CheckpointModel).where(
            CheckpointModel.task_id == task_id,
            CheckpointModel.step_seq.notin_(keep_subq),
        )
        result = await self.session.execute(stmt)
        return cursor_rowcount(result)


__all__ = ["CheckpointRepository"]
