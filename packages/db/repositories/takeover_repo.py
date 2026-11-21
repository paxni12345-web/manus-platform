"""Async repository for human-in-the-loop browser takeover sessions.

Callers: API takeover router/WS, worker runtime, and UnitOfWork.
Constraints: Enforces valid state transitions requested->active->released|expired.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.takeover import TakeoverState
from packages.db.models.takeover_session import TakeoverSessionModel
from packages.db.repositories.base import BaseRepo, cursor_rowcount


class TakeoverRepository(BaseRepo[TakeoverSessionModel]):
    """Repository managing browser takeover lifecycle and state transitions."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, TakeoverSessionModel)

    async def request(
        self,
        *,
        task_id: str,
        reason: str,
        requested_at: datetime | None = None,
        session_id: str | None = None,
    ) -> TakeoverSessionModel:
        """Create a new takeover session in requested state."""
        row = TakeoverSessionModel(
            id=session_id or new_ulid(),
            task_id=task_id,
            reason=reason,
            state=TakeoverState.requested.value,
            requested_at=requested_at or utc_now(),
        )
        return await self.add(row)

    async def activate(
        self, session_id: str, *, by_user: str, activated_at: datetime | None = None
    ) -> TakeoverSessionModel:
        """Transition a requested takeover session to active."""
        now = activated_at or utc_now()
        stmt = (
            update(TakeoverSessionModel)
            .where(
                TakeoverSessionModel.id == session_id,
                TakeoverSessionModel.state == TakeoverState.requested.value,
            )
            .values(
                state=TakeoverState.active.value,
                activated_at=now,
                by_user=by_user,
            )
            .execution_options(synchronize_session=False)
        )
        if not cursor_rowcount(await self.session.execute(stmt)):
            raise AppError(
                ErrorCode.TAKEOVER_CONFLICT,
                "Takeover session cannot be activated from its current state",
            )
        row = await self.get(session_id)
        if row is None:
            raise AppError(ErrorCode.TAKEOVER_CONFLICT, "Takeover session not found")
        await self.session.refresh(row)
        return row

    async def release(
        self, session_id: str, *, by_user: str, released_at: datetime | None = None
    ) -> TakeoverSessionModel:
        """Transition an active (or requested) takeover session to released."""
        now = released_at or utc_now()
        stmt = (
            update(TakeoverSessionModel)
            .where(
                TakeoverSessionModel.id == session_id,
                TakeoverSessionModel.state.in_(
                    (TakeoverState.requested.value, TakeoverState.active.value)
                ),
            )
            .values(
                state=TakeoverState.released.value,
                released_at=now,
                by_user=by_user,
            )
            .execution_options(synchronize_session=False)
        )
        if not cursor_rowcount(await self.session.execute(stmt)):
            raise AppError(
                ErrorCode.TAKEOVER_CONFLICT,
                "Takeover session cannot be released from its current state",
            )
        row = await self.get(session_id)
        if row is None:
            raise AppError(ErrorCode.TAKEOVER_CONFLICT, "Takeover session not found")
        await self.session.refresh(row)
        return row

    async def expire_due(self, *, cutoff: datetime) -> int:
        """Expire requested takeover sessions older than cutoff."""
        stmt = (
            update(TakeoverSessionModel)
            .where(
                TakeoverSessionModel.state == TakeoverState.requested.value,
                TakeoverSessionModel.requested_at <= cutoff,
            )
            .values(state=TakeoverState.expired.value)
            .execution_options(synchronize_session=False)
        )
        return cursor_rowcount(await self.session.execute(stmt))

    async def get_latest_for_task(self, task_id: str) -> TakeoverSessionModel | None:
        """Fetch the most recent takeover session for a task."""
        stmt = (
            select(TakeoverSessionModel)
            .where(TakeoverSessionModel.task_id == task_id)
            .order_by(TakeoverSessionModel.requested_at.desc())
        )
        return await self.session.scalar(stmt)


__all__ = ["TakeoverRepository"]
