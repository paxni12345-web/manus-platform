"""ORM model for programmatic user API keys.

Stores hashed key material, lookup prefixes, scopes, and revocation state.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import JSONB_VARIANT, ULID_TYPE, Base, CreatedAtMixin, UlidPkMixin


class ApiKeyModel(UlidPkMixin, CreatedAtMixin, Base):
    """Hashed API credential bound to a user account and permission scopes."""

    __tablename__ = "api_keys"

    user_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False, default="default")
    prefix: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        unique=True,
        index=True,
    )
    key_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    scopes: Mapped[list[Any]] = mapped_column(
        JSONB_VARIANT,
        nullable=False,
        default=list,
    )
    last_used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )


__all__ = ["ApiKeyModel"]
