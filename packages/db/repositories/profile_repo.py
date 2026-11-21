"""Async repository for encrypted browser profile vault metadata.

Callers: Browser profile vault service, worker profile sync, and UnitOfWork.
Constraints: Scoped strictly by user_id; unique (user_id, name).
"""

from __future__ import annotations

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid, utc_now
from packages.db.models.browser_profile import BrowserProfileModel
from packages.db.repositories.base import BaseRepo, cursor_rowcount


class ProfileRepository(BaseRepo[BrowserProfileModel]):
    """Repository managing encrypted browser session profile metadata."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, BrowserProfileModel)

    async def create(
        self,
        *,
        user_id: str,
        name: str,
        storage_key: str,
        key_id: str,
        profile_id: str | None = None,
    ) -> BrowserProfileModel:
        """Create a browser profile metadata entry."""
        profile = BrowserProfileModel(
            id=profile_id or new_ulid(),
            user_id=user_id,
            name=name.strip(),
            storage_key=storage_key,
            key_id=key_id,
        )
        return await self.add(profile)

    async def get_by_name(self, user_id: str, name: str) -> BrowserProfileModel | None:
        """Fetch a user's browser profile by name."""
        stmt = select(BrowserProfileModel).where(
            BrowserProfileModel.user_id == user_id,
            BrowserProfileModel.name == name.strip(),
        )
        return await self.session.scalar(stmt)

    async def list_by_user(self, user_id: str) -> list[BrowserProfileModel]:
        """List all browser profiles belonging to user_id."""
        stmt = (
            select(BrowserProfileModel)
            .where(BrowserProfileModel.user_id == user_id)
            .order_by(BrowserProfileModel.updated_at.desc())
        )
        return list((await self.session.scalars(stmt)).all())

    async def update_storage_key(
        self,
        profile_id: str,
        *,
        user_id: str,
        storage_key: str,
        key_id: str,
    ) -> bool:
        """Update S3 storage_key and key_id after profile sync."""
        stmt = (
            update(BrowserProfileModel)
            .where(
                BrowserProfileModel.id == profile_id,
                BrowserProfileModel.user_id == user_id,
            )
            .values(storage_key=storage_key, key_id=key_id, updated_at=utc_now())
            .execution_options(synchronize_session=False)
        )
        return bool(cursor_rowcount(await self.session.execute(stmt)))

    async def delete_profile(self, profile_id: str, *, user_id: str) -> bool:
        """Delete a user-owned browser profile record."""
        stmt = delete(BrowserProfileModel).where(
            BrowserProfileModel.id == profile_id,
            BrowserProfileModel.user_id == user_id,
        )
        return bool(cursor_rowcount(await self.session.execute(stmt)))


__all__ = ["ProfileRepository"]
