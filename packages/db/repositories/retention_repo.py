"""Async repository for PDPA/GDPR data export and deletion retention jobs.

Callers: Retention worker, API privacy router, and UnitOfWork.
Constraints: Scoped by (owner_type, owner_id); tracks completion and artifact_key.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid, utc_now
from packages.db.models.retention_job import RetentionJobModel
from packages.db.repositories.base import BaseRepo, cursor_rowcount


class RetentionRepository(BaseRepo[RetentionJobModel]):
    """Repository managing asynchronous data export and deletion jobs."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, RetentionJobModel)

    async def create_job(
        self,
        *,
        kind: str,
        owner_type: str,
        owner_id: str,
        job_id: str | None = None,
    ) -> RetentionJobModel:
        """Enqueue a new export or deletion retention job."""
        job = RetentionJobModel(
            id=job_id or new_ulid(),
            kind=kind,
            owner_type=owner_type,
            owner_id=owner_id,
            status="queued",
        )
        return await self.add(job)

    async def list_by_owner(
        self, owner_type: str, owner_id: str
    ) -> list[RetentionJobModel]:
        """List retention jobs for an owner ordered newest-first."""
        stmt = (
            select(RetentionJobModel)
            .where(
                RetentionJobModel.owner_type == owner_type,
                RetentionJobModel.owner_id == owner_id,
            )
            .order_by(RetentionJobModel.requested_at.desc())
        )
        return list((await self.session.scalars(stmt)).all())

    async def complete_job(
        self,
        job_id: str,
        *,
        status: str = "completed",
        artifact_key: str | None = None,
        completed_at: datetime | None = None,
    ) -> bool:
        """Mark a retention job as completed or failed."""
        stmt = (
            update(RetentionJobModel)
            .where(RetentionJobModel.id == job_id)
            .values(
                status=status,
                artifact_key=artifact_key,
                completed_at=completed_at or utc_now(),
            )
            .execution_options(synchronize_session=False)
        )
        return bool(cursor_rowcount(await self.session.execute(stmt)))


__all__ = ["RetentionRepository"]
