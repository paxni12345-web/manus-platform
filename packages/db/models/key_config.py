"""ORM model for organization BYOK encryption key configuration.

Callers: EnterpriseRepository, org_keys router, and Alembic migrations.
Constraints: Stores key_ref only, never raw key material.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import ULID_TYPE, Base, TimestampMixin, UlidPkMixin


class OrgKeyConfigModel(UlidPkMixin, TimestampMixin, Base):
    """Customer-managed encryption key (BYOK) metadata bound to an organization."""

    __tablename__ = "org_key_configs"

    org_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    key_ref: Mapped[str] = mapped_column(String(512), nullable=False)
    state: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    rotated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


__all__ = ["OrgKeyConfigModel"]
