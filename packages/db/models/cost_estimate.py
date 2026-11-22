"""ORM model for pre-run and post-run task cost estimates vs actual spend.

Callers: cost_estimate_repo, API cost_estimates router, and Alembic metadata.
Constraints: Uses Decimal/NUMERIC(12, 6); decoupled from deferred E9 tables.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import (
    JSONB_VARIANT,
    MONEY_TYPE,
    ULID_TYPE,
    Base,
    CreatedAtMixin,
    UlidPkMixin,
)


class CostEstimateModel(UlidPkMixin, CreatedAtMixin, Base):
    """Persisted min/likely/max cost forecast and optional actual USD spend."""

    __tablename__ = "cost_estimates"
    __table_args__ = (
        Index("ix_cost_estimates_user_created", "user_id", "created_at"),
        CheckConstraint(
            "min_usd >= 0 AND likely_usd >= min_usd AND max_usd >= likely_usd",
            name="ck_cost_estimates_range_order",
        ),
        CheckConstraint(
            "actual_usd IS NULL OR actual_usd >= 0",
            name="ck_cost_estimates_actual_nonneg",
        ),
    )

    user_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    task_id: Mapped[str | None] = mapped_column(
        ULID_TYPE,
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    min_usd: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    likely_usd: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    max_usd: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    actual_usd: Mapped[Decimal | None] = mapped_column(MONEY_TYPE, nullable=True)
    drivers: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB_VARIANT, nullable=False, default=list
    )


__all__ = ["CostEstimateModel"]
