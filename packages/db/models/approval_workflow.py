"""ORM model for multi-approver (N-of-M) enterprise governance workflows.

Callers: EnterpriseRepository, org_keys router, ApprovalInbox UI.
Constraints: Tracks requested_by, required count, approvals list, and state.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import (
    JSONB_VARIANT,
    ULID_TYPE,
    Base,
    TimestampMixin,
    UlidPkMixin,
)


class ApprovalRequestMultiModel(UlidPkMixin, TimestampMixin, Base):
    """Multi-approver request for sensitive org operations (e.g. BYOK revoke)."""

    __tablename__ = "approval_requests_multi"

    org_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    action: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    requested_by: Mapped[str] = mapped_column(String(128), nullable=False)
    required: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    approvals: Mapped[list[str]] = mapped_column(
        JSONB_VARIANT,
        nullable=False,
        default=list,
    )
    state: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending", index=True
    )
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


__all__ = ["ApprovalRequestMultiModel"]
