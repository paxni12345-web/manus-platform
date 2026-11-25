"""ORM model for organization SSO (OIDC/SAML) identity provider connections.

Callers: SsoRepository, SSO API router, and Alembic migrations.
Constraints: type is 'oidc' or 'saml'; config stores provider metadata as JSONB.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import JSONB_VARIANT, ULID_TYPE, Base, CreatedAtMixin, UlidPkMixin


class SsoConnectionModel(UlidPkMixin, CreatedAtMixin, Base):
    """Persistent SSO identity provider configuration bound to an organization."""

    __tablename__ = "sso_connections"

    org_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    type: Mapped[str] = mapped_column(String(16), nullable=False)
    config: Mapped[dict[str, Any]] = mapped_column(
        JSONB_VARIANT,
        nullable=False,
        default=dict,
    )
    domain: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )


__all__ = ["SsoConnectionModel"]
