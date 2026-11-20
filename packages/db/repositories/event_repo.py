"""Async repository for append-only task events with atomic sequence allocation.

Callers: Event persistence sink, SSE Last-Event-ID backfill, and replay builder.
Constraints: Allocates gap-free contiguous seq per task on Postgres and SQLite.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any

from sqlalchemy import func, insert, literal, select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.events.base import EventType
from packages.db.models import EventModel, TaskModel
from packages.db.repositories.base import BaseRepo, cursor_rowcount, is_postgresql

_SQLITE_MAX_ATTEMPTS = 32


class EventRepository(BaseRepo[EventModel]):
    """Repository guaranteeing strictly ordered, gap-free per-task event logs."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, EventModel)

    async def append(
        self,
        *,
        task_id: str,
        event_type: EventType | str,
        payload: dict[str, Any],
        event_id: str | None = None,
        created_at: datetime | None = None,
    ) -> EventModel:
        """Append an event while atomically allocating the next contiguous task seq."""
        type_str = (
            event_type.value
            if isinstance(event_type, EventType)
            else EventType(event_type).value
        )
        eid = event_id or new_ulid()
        ts = created_at or utc_now()

        if is_postgresql(self.session):
            return await self._append_postgres(task_id, eid, type_str, payload, ts)
        return await self._append_sqlite_atomic(task_id, eid, type_str, payload, ts)

    async def _append_postgres(
        self,
        task_id: str,
        event_id: str,
        event_type: str,
        payload: dict[str, Any],
        created_at: datetime,
    ) -> EventModel:
        # Lock the parent task row so concurrent transactions serialize per task.
        locked = await self.session.scalar(
            select(TaskModel.id).where(TaskModel.id == task_id).with_for_update()
        )
        if locked is None:
            raise AppError(ErrorCode.NOT_FOUND_TASK, f"Task {task_id!r} not found")

        max_seq = await self.session.scalar(
            select(func.coalesce(func.max(EventModel.seq), 0)).where(
                EventModel.task_id == task_id
            )
        )
        next_seq = int(max_seq or 0) + 1
        event = EventModel(
            id=event_id,
            task_id=task_id,
            seq=next_seq,
            type=event_type,
            payload=dict(payload),
            created_at=created_at,
        )
        return await self.add(event)

    async def _append_sqlite_atomic(
        self,
        task_id: str,
        event_id: str,
        event_type: str,
        payload: dict[str, Any],
        created_at: datetime,
    ) -> EventModel:
        next_seq_expr = (
            select(func.coalesce(func.max(EventModel.seq), 0) + 1)
            .where(EventModel.task_id == task_id)
            .scalar_subquery()
        )
        insert_select = select(
            literal(event_id).label("id"),
            literal(task_id).label("task_id"),
            next_seq_expr.label("seq"),
            literal(event_type).label("type"),
            literal(dict(payload), type_=EventModel.payload.type).label("payload"),
            literal(created_at, type_=EventModel.created_at.type).label("created_at"),
        ).where(select(TaskModel.id).where(TaskModel.id == task_id).exists())
        stmt = insert(EventModel).from_select(
            ["id", "task_id", "seq", "type", "payload", "created_at"],
            insert_select,
        )

        last_exc: Exception | None = None
        for attempt in range(_SQLITE_MAX_ATTEMPTS):
            try:
                async with self.session.begin_nested():
                    result = await self.session.execute(stmt)
                if not cursor_rowcount(result):
                    raise AppError(
                        ErrorCode.NOT_FOUND_TASK, f"Task {task_id!r} not found"
                    )
                created = await self.get(event_id)
                if created is None:
                    raise AppError(
                        ErrorCode.INTERNAL_ERROR,
                        f"Inserted event {event_id!r} could not be loaded",
                    )
                return created
            except (IntegrityError, OperationalError) as exc:
                last_exc = exc
                await asyncio.sleep(min(0.05, 0.002 * (attempt + 1)))

        raise AppError(
            ErrorCode.INTERNAL_ERROR,
            f"Failed to allocate event seq for task {task_id!r}",
        ) from last_exc

    async def list_since(
        self,
        task_id: str,
        since_seq: int = 0,
        limit: int = 200,
    ) -> list[EventModel]:
        """Fetch ordered events with seq > since_seq for SSE backfill and replay."""
        if since_seq < 0 or limit < 1:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "since_seq must be >= 0 and limit must be >= 1",
            )
        stmt = (
            select(EventModel)
            .where(EventModel.task_id == task_id, EventModel.seq > since_seq)
            .order_by(EventModel.seq.asc())
            .limit(limit)
        )
        return list((await self.session.scalars(stmt)).all())

    async def get_latest_seq(self, task_id: str) -> int:
        """Return the highest assigned event seq for a task, or 0 if empty."""
        val = await self.session.scalar(
            select(func.coalesce(func.max(EventModel.seq), 0)).where(
                EventModel.task_id == task_id
            )
        )
        return int(val or 0)


__all__ = ["EventRepository"]
