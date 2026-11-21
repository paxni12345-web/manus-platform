"""Async repository for long-term memory items with soft/hard delete and expiry.

Callers: Memory service, API memory router, and UnitOfWork.
Constraints: Strictly scoped by (scope, owner_id); hard_delete removes chunks.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import delete, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.memory import MemorySensitivity
from packages.db.models.memory_chunk import MemoryChunkModel
from packages.db.models.memory_item import MemoryItemModel
from packages.db.repositories.base import BaseRepo, cursor_rowcount


class MemoryRepository(BaseRepo[MemoryItemModel]):
    """Repository managing scoped memory items, soft deletion, and expiration."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, MemoryItemModel)

    async def add_item(
        self,
        *,
        scope: str,
        owner_id: str,
        kind: str,
        text: str,
        source: str = "",
        sensitivity: str = MemorySensitivity.internal.value,
        expires_at: datetime | None = None,
        item_id: str | None = None,
    ) -> MemoryItemModel:
        """Persist a new memory item."""
        record = MemoryItemModel(
            id=item_id or new_ulid(),
            scope=scope,
            owner_id=owner_id,
            kind=kind,
            text=text,
            source=source,
            sensitivity=sensitivity,
            expires_at=expires_at,
        )
        return await self.add(record)

    async def search_by_filters(
        self,
        *,
        scope: str,
        owner_id: str,
        kind: str | None = None,
        include_expired: bool = False,
        limit: int = 50,
    ) -> list[MemoryItemModel]:
        """List active (non-deleted) memory items matching scope and owner."""
        now = utc_now()
        stmt = select(MemoryItemModel).where(
            MemoryItemModel.scope == scope,
            MemoryItemModel.owner_id == owner_id,
            MemoryItemModel.deleted_at.is_(None),
        )
        if kind is not None:
            stmt = stmt.where(MemoryItemModel.kind == kind)
        if not include_expired:
            stmt = stmt.where(
                or_(
                    MemoryItemModel.expires_at.is_(None),
                    MemoryItemModel.expires_at > now,
                )
            )
        stmt = stmt.order_by(MemoryItemModel.created_at.desc()).limit(limit)
        return list((await self.session.scalars(stmt)).all())

    async def soft_delete(
        self, item_id: str, *, owner_id: str, deleted_at: datetime | None = None
    ) -> bool:
        """Soft-delete an owner's memory item."""
        stmt = (
            update(MemoryItemModel)
            .where(
                MemoryItemModel.id == item_id,
                MemoryItemModel.owner_id == owner_id,
                MemoryItemModel.deleted_at.is_(None),
            )
            .values(deleted_at=deleted_at or utc_now())
            .execution_options(synchronize_session=False)
        )
        return bool(cursor_rowcount(await self.session.execute(stmt)))

    async def hard_delete(self, item_id: str, *, owner_id: str) -> bool:
        """Hard-delete an owner's memory item and its associated chunks."""
        await self.session.execute(
            delete(MemoryChunkModel).where(
                MemoryChunkModel.item_id == item_id,
                MemoryChunkModel.owner_id == owner_id,
            )
        )
        stmt = delete(MemoryItemModel).where(
            MemoryItemModel.id == item_id,
            MemoryItemModel.owner_id == owner_id,
        )
        return bool(cursor_rowcount(await self.session.execute(stmt)))

    async def expire_due(self, *, now: datetime | None = None) -> int:
        """Soft-delete all memory items whose expires_at has passed."""
        cutoff = now or utc_now()
        stmt = (
            update(MemoryItemModel)
            .where(
                MemoryItemModel.deleted_at.is_(None),
                MemoryItemModel.expires_at.is_not(None),
                MemoryItemModel.expires_at <= cutoff,
            )
            .values(deleted_at=cutoff)
            .execution_options(synchronize_session=False)
        )
        return cursor_rowcount(await self.session.execute(stmt))


__all__ = ["MemoryRepository"]
