"""ORM model for post-training and distillation job runs.

Callers: MLOpsRepository, mlops_worker, admin_mlops, and Alembic 0024.
Constraints: Tracks checkpoint_ref and cost for idempotent resume without double-bill.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import DateTime, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import (
    JSONB_VARIANT,
    MONEY_TYPE,
    Base,
    CreatedAtMixin,
    UlidPkMixin,
)


class TrainingRunModel(UlidPkMixin, CreatedAtMixin, Base):
    """Persistent state for a fine-tuning or distillation job."""

    __tablename__ = "training_runs"
    __table_args__ = (Index("ix_training_runs_state", "state"),)

    spec: Mapped[dict[str, Any]] = mapped_column(
        JSONB_VARIANT, nullable=False, default=dict
    )
    provider: Mapped[str] = mapped_column(
        String(64), nullable=False, default="local_trl", server_default="local_trl"
    )
    state: Mapped[str] = mapped_column(
        String(32), nullable=False, default="queued", server_default="queued"
    )
    checkpoint_ref: Mapped[str | None] = mapped_column(String(512), nullable=True)
    cost: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.000000")
    )
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


__all__ = ["TrainingRunModel"]
