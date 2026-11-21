"""Async repository for idempotent schedule job run records.

Callers: Scheduler loop, API schedules router, and UnitOfWork.
Constraints: UniqueConstraint(schedule_id, fired_at) deduplicates duplicate fires.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid
from packages.contracts.schedule import JobRunStatus
from packages.db.models.job_run import JobRunModel
from packages.db.repositories.base import BaseRepo, cursor_rowcount


class JobRunRepository(BaseRepo[JobRunModel]):
    """Repository managing idempotent schedule execution history."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, JobRunModel)

    async def record_fire(
        self,
        *,
        schedule_id: str,
        fired_at: datetime,
        task_id: str | None = None,
        status: str = JobRunStatus.pending.value,
        run_id: str | None = None,
    ) -> tuple[JobRunModel, bool]:
        """Idempotently record a schedule firing; returns (row, created)."""
        stmt = select(JobRunModel).where(
            JobRunModel.schedule_id == schedule_id,
            JobRunModel.fired_at == fired_at,
        )
        existing = await self.session.scalar(stmt)
        if existing is not None:
            return (existing, False)

        row = JobRunModel(
            id=run_id or new_ulid(),
            schedule_id=schedule_id,
            task_id=task_id,
            fired_at=fired_at,
            status=status,
        )
        try:
            async with self.session.begin_nested():
                self.session.add(row)
                await self.session.flush()
            return (row, True)
        except IntegrityError:
            raced = await self.session.scalar(stmt)
            if raced is not None:
                return (raced, False)
            raise

    async def update_status(
        self,
        run_id: str,
        *,
        status: str,
        task_id: str | None = None,
        error: str | None = None,
    ) -> bool:
        """Update job run status, linked task_id, or error message."""
        values: dict[str, object] = {"status": status}
        if task_id is not None:
            values["task_id"] = task_id
        if error is not None:
            values["error"] = error
        stmt = (
            update(JobRunModel)
            .where(JobRunModel.id == run_id)
            .values(**values)
            .execution_options(synchronize_session=False)
        )
        return bool(cursor_rowcount(await self.session.execute(stmt)))

    async def history(self, schedule_id: str, *, limit: int = 50) -> list[JobRunModel]:
        """Return recent job runs for a schedule ordered newest-first."""
        stmt = (
            select(JobRunModel)
            .where(JobRunModel.schedule_id == schedule_id)
            .order_by(JobRunModel.fired_at.desc())
            .limit(limit)
            .execution_options(populate_existing=True)
        )
        return list((await self.session.scalars(stmt)).all())


__all__ = ["JobRunRepository"]
