"""ORM model for progressive model and prompt rollouts with guardrails.

Callers: MLOpsRepository, admin_mlops, and Alembic 0024.
Constraints: Tracks stage (shadow/canary/production/rolled_back) and guardrails JSONB.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column

from packages.contracts.common import utc_now
from packages.contracts.mlops import RolloutStage
from packages.db.base import JSONB_VARIANT, Base, UlidPkMixin


class RolloutModel(UlidPkMixin, Base):
    """Progressive promotion rollout state and automated guardrail thresholds."""

    __tablename__ = "rollouts"
    __table_args__ = (
        Index("ix_rollouts_subject", "subject_type", "subject_ref"),
        Index("ix_rollouts_stage", "stage"),
    )

    subject_type: Mapped[str] = mapped_column(String(32), nullable=False)
    subject_ref: Mapped[str] = mapped_column(String(160), nullable=False)
    stage: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=RolloutStage.shadow.value,
        server_default=RolloutStage.shadow.value,
    )
    guardrails: Mapped[dict[str, Any]] = mapped_column(
        JSONB_VARIANT, nullable=False, default=dict
    )
    state: Mapped[str] = mapped_column(
        String(32), nullable=False, default="active", server_default="active"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
    )


__all__ = ["RolloutModel"]
