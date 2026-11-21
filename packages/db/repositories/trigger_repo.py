"""Async repository for event-driven task triggers.

Callers: Webhook trigger handler, API triggers router, and UnitOfWork.
Constraints: Stores secret_hash only; never stores plaintext webhook secrets.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid, utc_now
from packages.db.models.trigger import TriggerModel
from packages.db.repositories.base import BaseRepo, cursor_rowcount


class TriggerRepository(BaseRepo[TriggerModel]):
    """Repository managing webhook, email, and connector_event triggers."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, TriggerModel)

    async def create(
        self,
        *,
        owner_type: str,
        owner_id: str,
        type: str,
        secret_hash: str,
        prompt_template: str,
        filter: dict[str, Any] | None = None,
        enabled: bool = True,
        trigger_id: str | None = None,
    ) -> TriggerModel:
        """Persist a new event-driven trigger."""
        record = TriggerModel(
            id=trigger_id or new_ulid(),
            owner_type=owner_type,
            owner_id=owner_id,
            type=type,
            secret_hash=secret_hash,
            filter=dict(filter or {}),
            prompt_template=prompt_template,
            enabled=enabled,
        )
        return await self.add(record)

    async def find_by_secret_hash(
        self, secret_hash: str, *, only_enabled: bool = True
    ) -> TriggerModel | None:
        """Look up a trigger by its SHA-256 secret hash."""
        stmt = select(TriggerModel).where(TriggerModel.secret_hash == secret_hash)
        if only_enabled:
            stmt = stmt.where(TriggerModel.enabled.is_(True))
        return await self.session.scalar(stmt)

    async def list_by_owner(self, owner_type: str, owner_id: str) -> list[TriggerModel]:
        """List triggers owned by an owner."""
        stmt = (
            select(TriggerModel)
            .where(
                TriggerModel.owner_type == owner_type,
                TriggerModel.owner_id == owner_id,
            )
            .order_by(TriggerModel.created_at.desc())
        )
        return list((await self.session.scalars(stmt)).all())

    async def set_enabled(
        self, trigger_id: str, *, owner_type: str, owner_id: str, enabled: bool
    ) -> bool:
        """Enable or disable an owner's trigger."""
        stmt = (
            update(TriggerModel)
            .where(
                TriggerModel.id == trigger_id,
                TriggerModel.owner_type == owner_type,
                TriggerModel.owner_id == owner_id,
            )
            .values(enabled=enabled)
            .execution_options(synchronize_session=False)
        )
        return bool(cursor_rowcount(await self.session.execute(stmt)))

    async def mark_fired(
        self, trigger_id: str, *, fired_at: datetime | None = None
    ) -> bool:
        """Update last_fired_at timestamp when a trigger fires."""
        stmt = (
            update(TriggerModel)
            .where(TriggerModel.id == trigger_id)
            .values(last_fired_at=fired_at or utc_now())
            .execution_options(synchronize_session=False)
        )
        return bool(cursor_rowcount(await self.session.execute(stmt)))

    async def delete_trigger(
        self, trigger_id: str, *, owner_type: str, owner_id: str
    ) -> bool:
        """Delete a trigger scoped to its owner."""
        stmt = delete(TriggerModel).where(
            TriggerModel.id == trigger_id,
            TriggerModel.owner_type == owner_type,
            TriggerModel.owner_id == owner_id,
        )
        return bool(cursor_rowcount(await self.session.execute(stmt)))


__all__ = ["TriggerRepository"]
