"""ORM model for linked external connector accounts (no plaintext tokens).

Callers: connector_repo, connectors service, and Alembic migrations.
Constraints: Plaintext OAuth/API tokens are never stored here; see connector_tokens.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.contracts.connector import ConnectorStatus
from packages.db.base import JSONB_VARIANT, ULID_TYPE, Base, CreatedAtMixin, UlidPkMixin


class ConnectorAccountModel(UlidPkMixin, CreatedAtMixin, Base):
    """Linked SaaS connector account metadata owned by a user or organization."""

    __tablename__ = "connector_accounts"
    __table_args__ = (
        Index(
            "ix_connector_accounts_owner_connector",
            "owner_type",
            "owner_id",
            "connector_id",
        ),
    )

    owner_type: Mapped[str] = mapped_column(
        String(16), nullable=False, default="user", server_default="user"
    )
    owner_id: Mapped[str] = mapped_column(ULID_TYPE, nullable=False)
    connector_id: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=ConnectorStatus.active.value,
        server_default=ConnectorStatus.active.value,
    )
    scopes: Mapped[list[str]] = mapped_column(
        JSONB_VARIANT, nullable=False, default=list
    )
    token_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


__all__ = ["ConnectorAccountModel"]
