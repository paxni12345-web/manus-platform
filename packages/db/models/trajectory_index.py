"""ORM model for redacted MLOps trajectory index rows.

Callers: MLOpsRepository, consent_sweeper, mlops_worker, and Alembic 0024.
Constraints: Stores only redacted storage_key and owner_hash; never raw PII.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.contracts.mlops import ConsentScope
from packages.db.base import Base, CreatedAtMixin, UlidPkMixin


class TrajectoryIndexModel(UlidPkMixin, CreatedAtMixin, Base):
    """Index record for a redacted execution trajectory in object storage."""

    __tablename__ = "trajectory_index"
    __table_args__ = (
        Index("ix_trajectory_index_task_id", "task_id"),
        Index("ix_trajectory_index_owner_hash", "owner_hash"),
        Index("ix_trajectory_index_consent_scope", "consent_scope"),
    )

    task_id: Mapped[str] = mapped_column(String(128), nullable=False)
    owner_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    region: Mapped[str] = mapped_column(String(32), nullable=False)
    consent_scope: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=ConsentScope.eval_only.value,
        server_default=ConsentScope.eval_only.value,
    )
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    step_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    outcome: Mapped[str] = mapped_column(
        String(32), nullable=False, default="unknown", server_default="unknown"
    )
    redacted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


__all__ = ["TrajectoryIndexModel"]
