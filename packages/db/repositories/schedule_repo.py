"""Async repository for recurring and one-time task schedules.

Callers: Scheduler loop, API schedules router, and UnitOfWork.
Constraints: Uses FOR UPDATE SKIP LOCKED on PostgreSQL for concurrent worker safety.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.schedule import MisfirePolicy
from packages.db.models.schedule import ScheduleModel
from packages.db.repositories.base import BaseRepo, cursor_rowcount, is_postgresql


class ScheduleRepository(BaseRepo[ScheduleModel]):
    """Repository managing task schedules and concurrent due-schedule claiming."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, ScheduleModel)

    async def create(
        self,
        *,
        owner_type: str,
        owner_id: str,
        kind: str,
        expr: str,
        timezone: str = "UTC",
        prompt: str | None = None,
        template_id: str | None = None,
        misfire_policy: str = MisfirePolicy.skip.value,
        max_concurrent: int = 1,
        next_run_at: datetime | None = None,
        enabled: bool = True,
        schedule_id: str | None = None,
    ) -> ScheduleModel:
        """Persist a new schedule."""
        record = ScheduleModel(
            id=schedule_id or new_ulid(),
            owner_type=owner_type,
            owner_id=owner_id,
            kind=kind,
            expr=expr,
            timezone=timezone,
            prompt=prompt,
            template_id=template_id,
            misfire_policy=misfire_policy,
            max_concurrent=max_concurrent,
            next_run_at=next_run_at,
            enabled=enabled,
        )
        return await self.add(record)

    async def due(
        self, *, now: datetime | None = None, limit: int = 20
    ) -> list[ScheduleModel]:
        """Fetch enabled schedules due at or before now using SKIP LOCKED on PG."""
        cutoff = now or utc_now()
        stmt = (
            select(ScheduleModel)
            .where(
                ScheduleModel.enabled.is_(True),
                ScheduleModel.next_run_at.is_not(None),
                ScheduleModel.next_run_at <= cutoff,
            )
            .order_by(ScheduleModel.next_run_at.asc())
            .limit(limit)
        )
        if is_postgresql(self.session):
            stmt = stmt.with_for_update(skip_locked=True)
        return list((await self.session.scalars(stmt)).all())

    async def advance_next_run(
        self,
        schedule_id: str,
        *,
        expected_next_run_at: datetime | None,
        new_next_run_at: datetime | None,
        disable: bool = False,
    ) -> bool:
        """Compare-and-swap next_run_at so concurrent workers never double-advance."""
        stmt = update(ScheduleModel).where(ScheduleModel.id == schedule_id)
        if expected_next_run_at is not None:
            stmt = stmt.where(ScheduleModel.next_run_at == expected_next_run_at)
        values: dict[str, object] = {"next_run_at": new_next_run_at}
        if disable:
            values["enabled"] = False
        stmt = stmt.values(**values).execution_options(synchronize_session=False)
        return bool(cursor_rowcount(await self.session.execute(stmt)))

    async def pause(self, schedule_id: str) -> bool:
        """Disable a schedule without deleting it."""
        stmt = (
            update(ScheduleModel)
            .where(ScheduleModel.id == schedule_id, ScheduleModel.enabled.is_(True))
            .values(enabled=False)
            .execution_options(synchronize_session=False)
        )
        return bool(cursor_rowcount(await self.session.execute(stmt)))

    async def resume(
        self, schedule_id: str, *, next_run_at: datetime | None = None
    ) -> bool:
        """Re-enable a paused schedule."""
        values: dict[str, object] = {"enabled": True}
        if next_run_at is not None:
            values["next_run_at"] = next_run_at
        stmt = (
            update(ScheduleModel)
            .where(ScheduleModel.id == schedule_id)
            .values(**values)
            .execution_options(synchronize_session=False)
        )
        return bool(cursor_rowcount(await self.session.execute(stmt)))

    async def list_by_owner(
        self, owner_type: str, owner_id: str
    ) -> list[ScheduleModel]:
        """List schedules belonging to an owner."""
        stmt = (
            select(ScheduleModel)
            .where(
                ScheduleModel.owner_type == owner_type,
                ScheduleModel.owner_id == owner_id,
            )
            .order_by(ScheduleModel.created_at.desc())
        )
        return list((await self.session.scalars(stmt)).all())


__all__ = ["ScheduleRepository"]
