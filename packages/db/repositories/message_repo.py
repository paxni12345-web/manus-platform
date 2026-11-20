"""Async repository for task conversation messages ordered chronologically.

Callers: API message endpoints, worker history loader, and UnitOfWork.
Constraints: Preserves insertion order using (created_at, id) deterministic sort.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.message import Role
from packages.db.models import MessageModel
from packages.db.repositories.base import BaseRepo, KeysetPage


class MessageRepository(BaseRepo[MessageModel]):
    """Repository managing persistent conversation messages for tasks."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, MessageModel)

    async def append(
        self,
        *,
        task_id: str,
        role: Role,
        content: Any,
        attachments: Sequence[dict[str, Any]] = (),
        message_id: str | None = None,
        created_at: datetime | None = None,
    ) -> MessageModel:
        """Append a conversation turn to a task and flush immediately."""
        msg = MessageModel(
            id=message_id or new_ulid(),
            task_id=task_id,
            role=role.value,
            content=content,
            attachments=list(attachments),
            created_at=created_at or utc_now(),
        )
        return await self.add(msg)

    async def list_for_task(
        self,
        task_id: str,
        *,
        limit: int | None = None,
    ) -> list[MessageModel]:
        """Return messages for task_id in deterministic chronological order."""
        stmt = (
            select(MessageModel)
            .where(MessageModel.task_id == task_id)
            .order_by(MessageModel.created_at.asc(), MessageModel.id.asc())
        )
        if limit is not None:
            stmt = stmt.limit(limit)
        return list((await self.session.scalars(stmt)).all())

    async def list_paginated_for_task(
        self,
        task_id: str,
        *,
        cursor: str | None = None,
        limit: int = 50,
    ) -> KeysetPage[MessageModel]:
        """Return keyset-paginated messages for a task in chronological order."""
        return await self.paginate(
            cursor=cursor,
            limit=limit,
            criteria=(MessageModel.task_id == task_id,),
            order_column=MessageModel.created_at,
            id_column=MessageModel.id,
            descending=False,
        )


__all__ = ["MessageRepository"]
