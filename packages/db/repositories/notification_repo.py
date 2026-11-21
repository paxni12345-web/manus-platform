"""Async repository for idempotent user notifications and preference matrices.

Callers: Notification dispatcher, API notifications router, and UnitOfWork.
Constraints: Enforces dedupe via UniqueConstraint(user_id, channel, dedupe_key).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid, utc_now
from packages.db.models.notification import NotificationModel
from packages.db.models.notification_pref import NotificationPrefModel
from packages.db.repositories.base import BaseRepo, cursor_rowcount


class NotificationRepository(BaseRepo[NotificationModel]):
    """Repository managing deduplicated user notifications and preferences."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, NotificationModel)

    async def enqueue(
        self,
        *,
        user_id: str,
        channel: str,
        template: str,
        payload: dict[str, Any],
        dedupe_key: str,
        status: str = "pending",
        notification_id: str | None = None,
    ) -> tuple[NotificationModel, bool]:
        """Enqueue a notification idempotently by (user_id, channel, dedupe_key)."""
        stmt = select(NotificationModel).where(
            NotificationModel.user_id == user_id,
            NotificationModel.channel == channel,
            NotificationModel.dedupe_key == dedupe_key,
        )
        existing = await self.session.scalar(stmt)
        if existing is not None:
            return (existing, False)

        row = NotificationModel(
            id=notification_id or new_ulid(),
            user_id=user_id,
            channel=channel,
            template=template,
            payload=dict(payload),
            status=status,
            dedupe_key=dedupe_key,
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

    async def mark_read(
        self,
        notification_id: str,
        *,
        user_id: str,
        read_at: datetime | None = None,
    ) -> bool:
        """Mark a single notification as read for user_id."""
        stmt = (
            update(NotificationModel)
            .where(
                NotificationModel.id == notification_id,
                NotificationModel.user_id == user_id,
                NotificationModel.read_at.is_(None),
            )
            .values(read_at=read_at or utc_now())
            .execution_options(synchronize_session=False)
        )
        return bool(cursor_rowcount(await self.session.execute(stmt)))

    async def mark_all_read(
        self, user_id: str, *, read_at: datetime | None = None
    ) -> int:
        """Mark all unread notifications for user_id as read."""
        stmt = (
            update(NotificationModel)
            .where(
                NotificationModel.user_id == user_id,
                NotificationModel.read_at.is_(None),
            )
            .values(read_at=read_at or utc_now())
            .execution_options(synchronize_session=False)
        )
        return cursor_rowcount(await self.session.execute(stmt))

    async def list_unread(
        self, user_id: str, *, limit: int = 50
    ) -> list[NotificationModel]:
        """List unread notifications for user_id ordered newest-first."""
        stmt = (
            select(NotificationModel)
            .where(
                NotificationModel.user_id == user_id,
                NotificationModel.read_at.is_(None),
            )
            .order_by(NotificationModel.created_at.desc())
            .limit(limit)
        )
        return list((await self.session.scalars(stmt)).all())

    async def get_prefs(self, user_id: str) -> NotificationPrefModel | None:
        """Fetch notification preferences for user_id."""
        return await self.session.get(NotificationPrefModel, user_id)

    async def put_prefs(
        self, *, user_id: str, matrix: dict[str, Any]
    ) -> NotificationPrefModel:
        """Upsert notification preference matrix for user_id."""
        existing = await self.get_prefs(user_id)
        if existing is not None:
            existing.matrix = dict(matrix)
            await self.session.flush()
            return existing
        pref = NotificationPrefModel(user_id=user_id, matrix=dict(matrix))
        self.session.add(pref)
        await self.session.flush()
        return pref


__all__ = ["NotificationRepository"]
