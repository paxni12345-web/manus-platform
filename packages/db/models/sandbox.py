"""ORM model for isolated tool-execution sandboxes.

Tracks active, warm-pool, idle, and snapshotted container/VM sandboxes.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.contracts.sandbox import SandboxStatus
from packages.db.base import ULID_TYPE, Base, CreatedAtMixin, UlidPkMixin


class SandboxModel(UlidPkMixin, CreatedAtMixin, Base):
    """Persistent state record for an execution sandbox instance."""

    __tablename__ = "sandboxes"
    __table_args__ = (Index("ix_sandboxes_status_provider", "status", "provider"),)

    task_id: Mapped[str | None] = mapped_column(
        ULID_TYPE,
        ForeignKey("tasks.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    provider: Mapped[str] = mapped_column(String(32), nullable=False, default="docker")
    external_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=SandboxStatus.creating.value,
        index=True,
    )
    endpoint: Mapped[str | None] = mapped_column(String(512), nullable=True)
    last_activity_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        index=True,
    )
    snapshot_key: Mapped[str | None] = mapped_column(String(1024), nullable=True)


__all__ = ["SandboxModel"]
