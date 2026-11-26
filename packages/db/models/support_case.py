"""ORM models for customer support cases and audited impersonation sessions.

Callers: SupportRepository, admin_support router, Alembic 0027.
Constraints: Every impersonation session MUST have non-empty reason and expires_at.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import (
    ULID_TYPE,
    Base,
    CreatedAtMixin,
    TimestampMixin,
    UlidPkMixin,
)


class SupportCaseModel(UlidPkMixin, TimestampMixin, Base):
    """Customer support ticket tracked by internal support staff."""

    __tablename__ = "support_cases"

    org_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    subject: Mapped[str] = mapped_column(String(240), nullable=False, default="")
    severity: Mapped[str] = mapped_column(String(32), nullable=False, default="medium")
    state: Mapped[str] = mapped_column(
        String(32), nullable=False, default="open", index=True
    )
    assignee: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)


class ImpersonationSessionModel(UlidPkMixin, CreatedAtMixin, Base):
    """Time-bounded, audited support impersonation session with mandatory reason."""

    __tablename__ = "impersonation_sessions"

    case_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("support_cases.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    admin_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    reason: Mapped[str] = mapped_column(String(512), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    consent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


__all__ = ["ImpersonationSessionModel", "SupportCaseModel"]
