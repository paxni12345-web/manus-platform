"""Async repository for DB-backed runtime feature flags.

Callers: Feature flag evaluator, API status/flags router, and UnitOfWork.
Constraints: Missing flags default to disabled (False).
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import utc_now
from packages.db.models.feature_flag import FeatureFlagModel
from packages.db.repositories.base import BaseRepo


class FlagRepository(BaseRepo[FeatureFlagModel]):
    """Repository managing runtime feature flags and targeting rules."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, FeatureFlagModel)

    async def get_flag(self, key: str) -> FeatureFlagModel | None:
        """Fetch a feature flag by key."""
        return await self.session.get(FeatureFlagModel, key)

    async def is_enabled(self, key: str) -> bool:
        """Return True only when the flag exists and enabled is True."""
        flag = await self.get_flag(key)
        return bool(flag is not None and flag.enabled)

    async def set_flag(
        self,
        key: str,
        *,
        enabled: bool,
        rules: dict[str, Any] | None = None,
    ) -> FeatureFlagModel:
        """Upsert a feature flag state and optional targeting rules."""
        existing = await self.get_flag(key)
        if existing is not None:
            existing.enabled = enabled
            if rules is not None:
                existing.rules = dict(rules)
            existing.updated_at = utc_now()
            await self.session.flush()
            return existing

        flag = FeatureFlagModel(key=key, enabled=enabled, rules=dict(rules or {}))
        return await self.add(flag)

    async def list_flags(self) -> list[FeatureFlagModel]:
        """List all feature flags ordered by key."""
        stmt = select(FeatureFlagModel).order_by(FeatureFlagModel.key.asc())
        return list((await self.session.scalars(stmt)).all())


__all__ = ["FlagRepository"]
