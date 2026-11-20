"""Async repository for hashed API key persistence, prefix lookup, and revocation.

Callers: Auth API key verifier, /v1/api-keys endpoints, and UnitOfWork.
Constraints: Rejects plaintext secrets; stores only cryptographic hashes + prefixes.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Final

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.db.models import ApiKeyModel
from packages.db.repositories.base import BaseRepo, cursor_rowcount

_DISALLOWED_RAW_PREFIXES: Final[tuple[str, ...]] = ("sk_", "mk_", "ak_", "rk_")


class ApiKeyRepository(BaseRepo[ApiKeyModel]):
    """Repository managing hashed API credentials and revocation metadata."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, ApiKeyModel)

    async def create(
        self,
        *,
        user_id: str,
        prefix: str,
        key_hash: str,
        name: str = "default",
        scopes: Sequence[str] = (),
        key_id: str | None = None,
    ) -> ApiKeyModel:
        """Persist a new API key record from an already-hashed secret digest only."""
        clean_prefix = prefix.strip()
        clean_hash = key_hash.strip()
        if not clean_prefix:
            raise AppError(
                ErrorCode.VALIDATION_ERROR, "API key prefix must be non-empty"
            )
        if (
            len(clean_hash) < 32
            or clean_hash == clean_prefix
            or clean_hash.startswith(_DISALLOWED_RAW_PREFIXES)
        ):
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "key_hash must contain a cryptographic digest, never a raw API key",
            )

        record = ApiKeyModel(
            id=key_id or new_ulid(),
            user_id=user_id,
            name=name.strip() or "default",
            prefix=clean_prefix,
            key_hash=clean_hash,
            scopes=list(scopes),
        )
        return await self.add(record)

    async def find_by_prefix(
        self, prefix: str, *, include_revoked: bool = False
    ) -> ApiKeyModel | None:
        """Look up an API key by prefix, filtering out revoked keys by default."""
        stmt = select(ApiKeyModel).where(ApiKeyModel.prefix == prefix.strip())
        if not include_revoked:
            stmt = stmt.where(ApiKeyModel.revoked_at.is_(None))
        return await self.session.scalar(stmt)

    async def list_by_user(
        self, user_id: str, *, include_revoked: bool = False
    ) -> list[ApiKeyModel]:
        """List API keys belonging to user_id ordered newest-first."""
        stmt = select(ApiKeyModel).where(ApiKeyModel.user_id == user_id)
        if not include_revoked:
            stmt = stmt.where(ApiKeyModel.revoked_at.is_(None))
        stmt = stmt.order_by(ApiKeyModel.created_at.desc(), ApiKeyModel.id.desc())
        return list((await self.session.scalars(stmt)).all())

    async def revoke(
        self,
        api_key_id: str,
        *,
        user_id: str | None = None,
        revoked_at: datetime | None = None,
    ) -> bool:
        """Atomically revoke an active API key, optionally scoped by user_id."""
        stmt = update(ApiKeyModel).where(
            ApiKeyModel.id == api_key_id,
            ApiKeyModel.revoked_at.is_(None),
        )
        if user_id is not None:
            stmt = stmt.where(ApiKeyModel.user_id == user_id)
        stmt = stmt.values(revoked_at=revoked_at or utc_now()).execution_options(
            synchronize_session=False
        )
        result = await self.session.execute(stmt)
        return bool(cursor_rowcount(result))

    async def touch(self, api_key_id: str, *, used_at: datetime | None = None) -> bool:
        """Update last_used_at timestamp for a non-revoked API key."""
        stmt = (
            update(ApiKeyModel)
            .where(ApiKeyModel.id == api_key_id, ApiKeyModel.revoked_at.is_(None))
            .values(last_used_at=used_at or func.now())
            .execution_options(synchronize_session=False)
        )
        result = await self.session.execute(stmt)
        return bool(cursor_rowcount(result))


__all__ = ["ApiKeyRepository"]
