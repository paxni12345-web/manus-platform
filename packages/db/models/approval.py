"""ORM model for human-in-the-loop approval gates.

Tracks risky tool or action requests awaiting expiry or user resolution.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.contracts.tool import RiskLevel
from packages.db.base import ULID_TYPE, Base, CreatedAtMixin, UlidPkMixin


class ApprovalModel(UlidPkMixin, CreatedAtMixin, Base):
    """Pending or resolved approval gate attached to a task step."""

    __tablename__ = "approvals"
    __table_args__ = (Index("ix_approvals_task_status", "task_id", "status"),)

    task_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    step_id: Mapped[str | None] = mapped_column(
        ULID_TYPE,
        ForeignKey("steps.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    action: Mapped[str] = mapped_column(String(512), nullable=False)
    risk: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=RiskLevel.high.value,
    )
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="pending",
        index=True,
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    resolved_by: Mapped[str | None] = mapped_column(
        ULID_TYPE,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )


__all__ = ["ApprovalModel"]
