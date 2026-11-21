"""Async repository for revocable, expirable task replay share links.

Callers: API share router, share service, and UnitOfWork.
Constraints: Stores token_hash only; resolve() rejects revoked or expired links.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid, utc_now
from packages.db.models.share_link import ShareLinkModel
from packages.db.repositories.base import BaseRepo, cursor_rowcount, ensure_utc


class ShareRepository(BaseRepo[ShareLinkModel]):
    """Repository managing task share links, revocation, and token resolution."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, ShareLinkModel)

    async def create(
        self,
        *,
        task_id: str,
        token_hash: str,
        created_by: str,
        expires_at: datetime | None = None,
        share_id: str | None = None,
    ) -> ShareLinkModel:
        """Create a new share link storing only the SHA-256 token_hash."""
        link = ShareLinkModel(
            id=share_id or new_ulid(),
            task_id=task_id,
            token_hash=token_hash,
            created_by=created_by,
            expires_at=expires_at,
        )
        return await self.add(link)

    async def revoke(
        self,
        share_id: str,
        *,
        created_by: str | None = None,
        revoked_at: datetime | None = None,
    ) -> bool:
        """Revoke a share link so it can no longer be resolved."""
        stmt = update(ShareLinkModel).where(
            ShareLinkModel.id == share_id,
            ShareLinkModel.revoked_at.is_(None),
        )
        if created_by is not None:
            stmt = stmt.where(ShareLinkModel.created_by == created_by)
        stmt = stmt.values(revoked_at=revoked_at or utc_now()).execution_options(
            synchronize_session=False
        )
        return bool(cursor_rowcount(await self.session.execute(stmt)))

    async def resolve(
        self, token_hash: str, *, now: datetime | None = None
    ) -> ShareLinkModel | None:
        """Resolve an active, unrevoked, unexpired share link by token_hash."""
        stmt = select(ShareLinkModel).where(
            ShareLinkModel.token_hash == token_hash,
            ShareLinkModel.revoked_at.is_(None),
        )
        link = await self.session.scalar(stmt)
        if link is None:
            return None
        if link.expires_at is not None and ensure_utc(link.expires_at) <= ensure_utc(
            now or utc_now()
        ):
            return None
        return link

    async def list_for_task(self, task_id: str) -> list[ShareLinkModel]:
        """List all share links for a task."""
        stmt = (
            select(ShareLinkModel)
            .where(ShareLinkModel.task_id == task_id)
            .order_by(ShareLinkModel.created_at.desc())
        )
        return list((await self.session.scalars(stmt)).all())


__all__ = ["ShareRepository"]
