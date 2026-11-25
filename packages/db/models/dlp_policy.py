"""ORM models for organization DLP policies and redacted DLP findings.

Callers: EnterpriseRepository, DLP router/middleware, and Alembic migrations.
Constraints: dlp_findings NEVER stores raw sensitive values (only ref_hash).
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import (
    JSONB_VARIANT,
    ULID_TYPE,
    Base,
    CreatedAtMixin,
    TimestampMixin,
    UlidPkMixin,
)


class DlpPolicyModel(UlidPkMixin, TimestampMixin, Base):
    """Versioned organization DLP policy configuration."""

    __tablename__ = "dlp_policies"

    org_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    policy: Mapped[dict[str, Any]] = mapped_column(
        JSONB_VARIANT,
        nullable=False,
        default=dict,
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    updated_by: Mapped[str] = mapped_column(String(128), nullable=False, default="")


class DlpFindingModel(UlidPkMixin, CreatedAtMixin, Base):
    """Redacted DLP match metadata; never stores raw sensitive matched values."""

    __tablename__ = "dlp_findings"
    __table_args__ = (Index("ix_dlp_findings_org_created", "org_id", "created_at"),)

    org_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    scan_point: Mapped[str] = mapped_column(String(32), nullable=False)
    type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    ref_hash: Mapped[str] = mapped_column(String(128), nullable=False)


__all__ = ["DlpFindingModel", "DlpPolicyModel"]
