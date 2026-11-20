"""Async repository for sandbox lifecycle tracking, TTL expiry, and warm-pool claims.

Callers: Sandbox manager, warm pool scheduler, TTL reaper worker, and UnitOfWork.
Constraints: Uses FOR UPDATE SKIP LOCKED on PostgreSQL with CAS fallback on SQLite.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.sandbox import SandboxStatus
from packages.db.models import SandboxModel
from packages.db.repositories.base import BaseRepo, cursor_rowcount, is_postgresql

_WARM_CLAIM_CANDIDATES = 8


class SandboxRepository(BaseRepo[SandboxModel]):
    """Repository managing execution sandbox records and warm-pool allocation."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, SandboxModel)

    async def create(
        self,
        *,
        external_id: str,
        provider: str = "docker",
        task_id: str | None = None,
        status: SandboxStatus = SandboxStatus.creating,
        endpoint: str | None = None,
        expires_at: datetime | None = None,
        snapshot_key: str | None = None,
        sandbox_id: str | None = None,
    ) -> SandboxModel:
        """Persist a newly provisioned or warm-pool sandbox instance."""
        sandbox = SandboxModel(
            id=sandbox_id or new_ulid(),
            task_id=task_id,
            provider=provider,
            external_id=external_id,
            status=status.value,
            endpoint=endpoint,
            last_activity_at=utc_now(),
            expires_at=expires_at,
            snapshot_key=snapshot_key,
        )
        return await self.add(sandbox)

    async def set_status(
        self,
        sandbox_id: str,
        status: SandboxStatus,
        *,
        task_id: str | None = None,
        endpoint: str | None = None,
        expires_at: datetime | None = None,
        touch_activity: bool = True,
    ) -> SandboxModel | None:
        """Update sandbox status and optional runtime metadata cleanly."""
        values: dict[str, Any] = {"status": status.value}
        if task_id is not None:
            values["task_id"] = task_id
        if endpoint is not None:
            values["endpoint"] = endpoint
        if expires_at is not None:
            values["expires_at"] = expires_at
        if touch_activity:
            values["last_activity_at"] = utc_now()

        stmt = (
            update(SandboxModel)
            .where(SandboxModel.id == sandbox_id)
            .values(**values)
            .execution_options(synchronize_session=False)
        )
        result = await self.session.execute(stmt)
        if not cursor_rowcount(result):
            return None
        return await self.session.scalar(
            select(SandboxModel)
            .where(SandboxModel.id == sandbox_id)
            .execution_options(populate_existing=True)
        )

    async def claim_warm(
        self,
        task_id: str,
        *,
        provider: str | None = None,
        expires_at: datetime | None = None,
    ) -> SandboxModel | None:
        """Atomically claim one ready warm-pool sandbox for task_id, or return None."""
        now = utc_now()
        criteria: list[Any] = [
            SandboxModel.task_id.is_(None),
            SandboxModel.status == SandboxStatus.ready.value,
            (SandboxModel.expires_at.is_(None) | (SandboxModel.expires_at > now)),
        ]
        if provider is not None:
            criteria.append(SandboxModel.provider == provider)

        if is_postgresql(self.session):
            stmt = (
                select(SandboxModel)
                .where(*criteria)
                .order_by(SandboxModel.created_at.asc(), SandboxModel.id.asc())
                .limit(1)
                .with_for_update(skip_locked=True)
            )
            claimed = await self.session.scalar(stmt)
            if claimed is None:
                return None
            claimed.task_id = task_id
            claimed.status = SandboxStatus.busy.value
            claimed.last_activity_at = now
            if expires_at is not None:
                claimed.expires_at = expires_at
            await self.session.flush()
            return claimed

        candidate_ids = list(
            (
                await self.session.scalars(
                    select(SandboxModel.id)
                    .where(*criteria)
                    .order_by(SandboxModel.created_at.asc(), SandboxModel.id.asc())
                    .limit(_WARM_CLAIM_CANDIDATES)
                )
            ).all()
        )
        for candidate_id in candidate_ids:
            claim_values: dict[str, Any] = {
                "task_id": task_id,
                "status": SandboxStatus.busy.value,
                "last_activity_at": now,
            }
            if expires_at is not None:
                claim_values["expires_at"] = expires_at
            upd = (
                update(SandboxModel)
                .where(
                    SandboxModel.id == candidate_id,
                    SandboxModel.task_id.is_(None),
                    SandboxModel.status == SandboxStatus.ready.value,
                )
                .values(**claim_values)
                .execution_options(synchronize_session=False)
            )
            res = await self.session.execute(upd)
            if cursor_rowcount(res):
                return await self.session.scalar(
                    select(SandboxModel)
                    .where(SandboxModel.id == candidate_id)
                    .execution_options(populate_existing=True)
                )
        return None

    async def find_expired(
        self,
        *,
        now: datetime | None = None,
        include_stopped: bool = False,
        limit: int = 100,
    ) -> list[SandboxModel]:
        """Find active or idle sandboxes whose expires_at timestamp has passed."""
        cutoff = now or utc_now()
        excluded = (
            (SandboxStatus.deleted.value,)
            if include_stopped
            else (SandboxStatus.deleted.value, SandboxStatus.stopped.value)
        )
        stmt = (
            select(SandboxModel)
            .where(
                SandboxModel.expires_at.is_not(None),
                SandboxModel.expires_at <= cutoff,
                SandboxModel.status.notin_(excluded),
            )
            .order_by(SandboxModel.expires_at.asc(), SandboxModel.id.asc())
            .limit(limit)
        )
        return list((await self.session.scalars(stmt)).all())

    async def attach_snapshot(
        self, sandbox_id: str, snapshot_key: str
    ) -> SandboxModel | None:
        """Persist an object-storage snapshot key on a sandbox record."""
        clean_key = snapshot_key.strip()
        if not clean_key:
            raise AppError(ErrorCode.VALIDATION_ERROR, "snapshot_key must be non-empty")
        stmt = (
            update(SandboxModel)
            .where(SandboxModel.id == sandbox_id)
            .values(snapshot_key=clean_key, last_activity_at=utc_now())
            .execution_options(synchronize_session=False)
        )
        result = await self.session.execute(stmt)
        if not cursor_rowcount(result):
            return None
        return await self.session.scalar(
            select(SandboxModel)
            .where(SandboxModel.id == sandbox_id)
            .execution_options(populate_existing=True)
        )

    async def get_by_task(self, task_id: str) -> SandboxModel | None:
        """Return the latest sandbox assigned to task_id, if any."""
        stmt = (
            select(SandboxModel)
            .where(
                SandboxModel.task_id == task_id,
                SandboxModel.status != SandboxStatus.deleted.value,
            )
            .order_by(SandboxModel.created_at.desc(), SandboxModel.id.desc())
            .limit(1)
        )
        return await self.session.scalar(stmt)


__all__ = ["SandboxRepository"]
