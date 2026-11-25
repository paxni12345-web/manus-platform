"""Async repository for organization SSO connections and SCIM bearer tokens.

Callers: apps/api/routers/sso.py, apps/api/routers/scim.py, packages/orgs/sso/*.
Constraints: <= 300 LOC; portable across PostgreSQL and SQLite.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.db.models.scim_token import ScimTokenModel
from packages.db.models.sso_connection import SsoConnectionModel
from packages.db.repositories.base import BaseRepo


class SsoRepository(BaseRepo[SsoConnectionModel]):
    """Async repository managing `sso_connections` and `scim_tokens`."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, SsoConnectionModel)

    async def create_connection(
        self,
        *,
        org_id: str,
        sso_type: str,
        domain: str,
        config: dict[str, Any],
        verified_at: datetime | None = None,
        connection_id: str | None = None,
    ) -> SsoConnectionModel:
        """Create and flush a new SSO connection for an organization."""
        if sso_type not in {"oidc", "saml"}:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                f"Unsupported SSO type '{sso_type}'; expected 'oidc' or 'saml'.",
            )
        normalized_domain = domain.strip().lower()
        conn = SsoConnectionModel(
            id=connection_id or new_ulid(),
            org_id=org_id,
            type=sso_type,
            domain=normalized_domain,
            config=dict(config),
            verified_at=verified_at,
            created_at=utc_now(),
        )
        return await self.add(conn)

    async def list_by_org(self, org_id: str) -> list[SsoConnectionModel]:
        """List all SSO connections configured for an organization."""
        stmt = (
            select(SsoConnectionModel)
            .where(SsoConnectionModel.org_id == org_id)
            .order_by(SsoConnectionModel.created_at.desc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_domain(self, domain: str) -> SsoConnectionModel | None:
        """Fetch an SSO connection by normalized email domain."""
        normalized = domain.strip().lower()
        stmt = select(SsoConnectionModel).where(SsoConnectionModel.domain == normalized)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def mark_domain_verified(
        self,
        connection_id: str,
        *,
        verified_at: datetime | None = None,
    ) -> SsoConnectionModel | None:
        """Mark an SSO connection's domain as verified and flush."""
        conn = await self.get(connection_id)
        if conn is None:
            return None
        conn.verified_at = verified_at or utc_now()
        await self.session.flush()
        return conn

    async def upsert_connection(
        self,
        *,
        org_id: str,
        sso_type: str,
        domain: str,
        config: dict[str, Any],
    ) -> SsoConnectionModel:
        """Create or update an organization's SSO connection for the given domain."""
        normalized = domain.strip().lower()
        stmt = select(SsoConnectionModel).where(
            SsoConnectionModel.org_id == org_id,
            SsoConnectionModel.domain == normalized,
        )
        existing = (await self.session.execute(stmt)).scalar_one_or_none()
        if existing is None:
            return await self.create_connection(
                org_id=org_id,
                sso_type=sso_type,
                domain=normalized,
                config=config,
            )
        if sso_type not in {"oidc", "saml"}:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                f"Unsupported SSO type '{sso_type}'; expected 'oidc' or 'saml'.",
            )
        existing.type = sso_type
        existing.config = dict(config)
        await self.session.flush()
        return existing

    async def create_scim_token(
        self,
        *,
        org_id: str,
        token_hash: str,
        token_id: str | None = None,
    ) -> ScimTokenModel:
        """Persist a hashed SCIM bearer token for an organization."""
        record = ScimTokenModel(
            id=token_id or new_ulid(),
            org_id=org_id,
            hash=token_hash,
            created_at=utc_now(),
        )
        self.session.add(record)
        await self.session.flush()
        return record

    async def find_scim_token_by_hash(self, token_hash: str) -> ScimTokenModel | None:
        """Look up an active (non-revoked) SCIM token by its SHA-256/HMAC hash."""
        stmt = select(ScimTokenModel).where(
            ScimTokenModel.hash == token_hash,
            ScimTokenModel.revoked_at.is_(None),
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_scim_tokens(self, org_id: str) -> list[ScimTokenModel]:
        """List all SCIM tokens for an organization, newest first."""
        stmt = (
            select(ScimTokenModel)
            .where(ScimTokenModel.org_id == org_id)
            .order_by(ScimTokenModel.created_at.desc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def touch_scim_token(self, token_id: str) -> None:
        """Update last_used_at timestamp for a SCIM token."""
        record = await self.session.get(ScimTokenModel, token_id)
        if record is not None:
            record.last_used_at = utc_now()
            await self.session.flush()

    async def revoke_scim_token(self, token_id: str) -> ScimTokenModel | None:
        """Revoke a SCIM token by setting revoked_at."""
        record = await self.session.get(ScimTokenModel, token_id)
        if record is None:
            return None
        record.revoked_at = utc_now()
        await self.session.flush()
        return record


__all__ = ["SsoRepository"]
