"""ORM model for organization SCIM 2.0 bearer provisioning tokens.

Callers: SsoRepository, SCIM API router, and Alembic migrations.
Constraints: Only salted/hashed token digests are stored; plaintext is never persisted.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import ULID_TYPE, Base, CreatedAtMixin, UlidPkMixin


class ScimTokenModel(UlidPkMixin, CreatedAtMixin, Base):
    """Hashed SCIM 2.0 bearer credential scoped to a single organization."""

    __tablename__ = "scim_tokens"

    org_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    hash: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        unique=True,
        index=True,
    )
    last_used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )


__all__ = ["ScimTokenModel"]
