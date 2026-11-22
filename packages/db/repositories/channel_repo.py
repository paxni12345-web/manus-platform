"""Repository for channel configs, external identities, and metadata logs."""

from __future__ import annotations

from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from packages.db.models.channel_config import ChannelConfigModel
from packages.db.models.channel_message_log import ChannelMessageLogModel
from packages.db.models.external_identity import ExternalIdentityModel


class ChannelRepository:
    """Async CRUD repository scoped by owner/user_id for channel tables."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def upsert_config(
        self,
        *,
        owner: str,
        channel: str,
        enabled: bool,
        credentials_ref: str,
        settings: dict[str, Any] | None = None,
    ) -> ChannelConfigModel:
        """Create or update a channel config owned by `owner`."""
        stmt = select(ChannelConfigModel).where(
            ChannelConfigModel.owner == owner,
            ChannelConfigModel.channel == channel,
        )
        existing = (await self._session.execute(stmt)).scalar_one_or_none()
        if existing is not None:
            existing.enabled = enabled
            existing.credentials_ref = credentials_ref
            existing.settings = dict(settings or {})
            await self._session.flush()
            return existing

        row = ChannelConfigModel(
            owner=owner,
            channel=channel,
            enabled=enabled,
            credentials_ref=credentials_ref,
            settings=dict(settings or {}),
        )
        self._session.add(row)
        await self._session.flush()
        return row

    async def list_configs(self, *, owner: str) -> list[ChannelConfigModel]:
        """Return only channel configs owned by `owner`."""
        stmt = (
            select(ChannelConfigModel)
            .where(ChannelConfigModel.owner == owner)
            .order_by(ChannelConfigModel.channel)
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def get_config(
        self, *, owner: str, channel: str
    ) -> ChannelConfigModel | None:
        """Return a specific channel config for `owner`."""
        stmt = select(ChannelConfigModel).where(
            ChannelConfigModel.owner == owner,
            ChannelConfigModel.channel == channel,
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def link_identity(
        self,
        *,
        channel: str,
        external_id_hash: str,
        user_id: str,
    ) -> ExternalIdentityModel:
        """Persist a hashed external identity bound to `user_id`."""
        stmt = select(ExternalIdentityModel).where(
            ExternalIdentityModel.channel == channel,
            ExternalIdentityModel.external_id_hash == external_id_hash,
        )
        existing = (await self._session.execute(stmt)).scalar_one_or_none()
        if existing is not None:
            existing.user_id = user_id
            await self._session.flush()
            return existing

        row = ExternalIdentityModel(
            channel=channel,
            external_id_hash=external_id_hash,
            user_id=user_id,
        )
        self._session.add(row)
        await self._session.flush()
        return row

    async def list_identities(self, *, user_id: str) -> list[ExternalIdentityModel]:
        """Return external identities linked to `user_id`."""
        stmt = select(ExternalIdentityModel).where(
            ExternalIdentityModel.user_id == user_id
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def unlink_user_identities(self, *, user_id: str) -> int:
        """Delete all external identities belonging to `user_id` (PDPA erasure)."""
        stmt = delete(ExternalIdentityModel).where(
            ExternalIdentityModel.user_id == user_id
        )
        res = await self._session.execute(stmt)
        await self._session.flush()
        return int(getattr(res, "rowcount", 0) or 0)

    async def append_log(
        self,
        *,
        channel: str,
        direction: str,
        event_id: str,
        status: str,
    ) -> ChannelMessageLogModel:
        """Record a metadata-only channel event log entry."""
        row = ChannelMessageLogModel(
            channel=channel,
            direction=direction,
            event_id=event_id,
            status=status,
        )
        self._session.add(row)
        await self._session.flush()
        return row


__all__ = ["ChannelRepository"]
