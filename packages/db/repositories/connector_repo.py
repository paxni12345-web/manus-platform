"""Async repository for connector accounts and envelope-encrypted tokens.

Callers: Connectors service, OAuth callback handler, and UnitOfWork.
Constraints: Never exposes plaintext tokens; token material lives in connector_tokens.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.connector import ConnectorStatus
from packages.db.models.connector_account import ConnectorAccountModel
from packages.db.models.connector_token import ConnectorTokenModel
from packages.db.repositories.base import BaseRepo, cursor_rowcount


class ConnectorRepository(BaseRepo[ConnectorAccountModel]):
    """Repository managing linked connector accounts and encrypted token rows."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, ConnectorAccountModel)

    async def create_account(
        self,
        *,
        owner_type: str,
        owner_id: str,
        connector_id: str,
        scopes: Sequence[str] = (),
        token_ref: str | None = None,
        expires_at: datetime | None = None,
        account_id: str | None = None,
    ) -> ConnectorAccountModel:
        """Create a new active connector account without storing any plaintext token."""
        account = ConnectorAccountModel(
            id=account_id or new_ulid(),
            owner_type=owner_type,
            owner_id=owner_id,
            connector_id=connector_id,
            status=ConnectorStatus.active.value,
            scopes=sorted(set(scopes)),
            token_ref=token_ref,
            expires_at=expires_at,
        )
        return await self.add(account)

    async def list_accounts(
        self, owner_type: str, owner_id: str
    ) -> list[ConnectorAccountModel]:
        """List all connector accounts belonging to an owner."""
        stmt = (
            select(ConnectorAccountModel)
            .where(
                ConnectorAccountModel.owner_type == owner_type,
                ConnectorAccountModel.owner_id == owner_id,
            )
            .order_by(ConnectorAccountModel.created_at.desc())
        )
        return list((await self.session.scalars(stmt)).all())

    async def find_active(
        self, owner_type: str, owner_id: str, connector_id: str
    ) -> ConnectorAccountModel | None:
        """Return the active account for an owner and connector_id, if any."""
        stmt = select(ConnectorAccountModel).where(
            ConnectorAccountModel.owner_type == owner_type,
            ConnectorAccountModel.owner_id == owner_id,
            ConnectorAccountModel.connector_id == connector_id,
            ConnectorAccountModel.status == ConnectorStatus.active.value,
        )
        return await self.session.scalar(stmt)

    async def mark_expired(self, account_id: str) -> bool:
        """Mark a connector account as expired."""
        stmt = (
            update(ConnectorAccountModel)
            .where(ConnectorAccountModel.id == account_id)
            .values(status=ConnectorStatus.expired.value)
            .execution_options(synchronize_session=False)
        )
        return bool(cursor_rowcount(await self.session.execute(stmt)))

    async def revoke_account(self, account_id: str) -> bool:
        """Mark a connector account as revoked."""
        stmt = (
            update(ConnectorAccountModel)
            .where(ConnectorAccountModel.id == account_id)
            .values(status=ConnectorStatus.revoked.value)
            .execution_options(synchronize_session=False)
        )
        return bool(cursor_rowcount(await self.session.execute(stmt)))

    async def upsert_token(
        self,
        *,
        account_id: str,
        ciphertext: bytes,
        key_id: str,
        nonce: bytes,
        token_ref: str | None = None,
    ) -> ConnectorTokenModel:
        """Store or rotate envelope-encrypted token material for an account."""
        now = utc_now()
        existing = await self.session.get(ConnectorTokenModel, account_id)
        if existing is not None:
            existing.ciphertext = ciphertext
            existing.key_id = key_id
            existing.nonce = nonce
            existing.rotated_at = now
            token_row = existing
        else:
            token_row = ConnectorTokenModel(
                account_id=account_id,
                ciphertext=ciphertext,
                key_id=key_id,
                nonce=nonce,
                rotated_at=now,
            )
            self.session.add(token_row)

        if token_ref is not None:
            await self.session.execute(
                update(ConnectorAccountModel)
                .where(ConnectorAccountModel.id == account_id)
                .values(token_ref=token_ref)
                .execution_options(synchronize_session=False)
            )
        await self.session.flush()
        return token_row

    async def get_token(self, account_id: str) -> ConnectorTokenModel | None:
        """Fetch the encrypted token record for an account."""
        return await self.session.get(ConnectorTokenModel, account_id)

    async def rotate_token_ref(
        self,
        *,
        account_id: str,
        new_token_ref: str,
        ciphertext: bytes,
        key_id: str,
        nonce: bytes,
        expires_at: datetime | None = None,
    ) -> bool:
        """Rotate token_ref and encrypted token bytes atomically."""
        await self.upsert_token(
            account_id=account_id,
            ciphertext=ciphertext,
            key_id=key_id,
            nonce=nonce,
            token_ref=new_token_ref,
        )
        values: dict[str, object] = {
            "token_ref": new_token_ref,
            "status": ConnectorStatus.active.value,
        }
        if expires_at is not None:
            values["expires_at"] = expires_at
        stmt = (
            update(ConnectorAccountModel)
            .where(ConnectorAccountModel.id == account_id)
            .values(**values)
            .execution_options(synchronize_session=False)
        )
        return bool(cursor_rowcount(await self.session.execute(stmt)))


__all__ = ["ConnectorRepository"]
