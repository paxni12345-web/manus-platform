"""ORM models for billing plans and user subscription periods.

Defines quota limits per plan and idempotent subscription state transitions.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.contracts.common import utc_now
from packages.db.base import (
    JSONB_VARIANT,
    MONEY_TYPE,
    ULID_TYPE,
    Base,
    TimestampMixin,
    UlidPkMixin,
)


class PlanModel(TimestampMixin, Base):
    """Tier definition specifying USD quotas and concurrency limits."""

    __tablename__ = "plans"
    __table_args__ = (
        CheckConstraint(
            "monthly_usd_quota >= 0",
            name="ck_plans_monthly_usd_quota_nonneg",
        ),
        CheckConstraint(
            "max_concurrent_tasks >= 1",
            name="ck_plans_max_concurrent_tasks_pos",
        ),
        CheckConstraint("max_task_usd >= 0", name="ck_plans_max_task_usd_nonneg"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    monthly_usd_quota: Mapped[Decimal] = mapped_column(
        MONEY_TYPE,
        nullable=False,
        default=Decimal("10.00"),
    )
    max_concurrent_tasks: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=2,
    )
    max_task_usd: Mapped[Decimal] = mapped_column(
        MONEY_TYPE,
        nullable=False,
        default=Decimal("1.00"),
    )
    features: Mapped[dict[str, Any]] = mapped_column(
        JSONB_VARIANT,
        nullable=False,
        default=dict,
    )


class SubscriptionModel(UlidPkMixin, TimestampMixin, Base):
    """User plan enrollment across a billing period."""

    __tablename__ = "subscriptions"
    __table_args__ = (Index("ix_subscriptions_user_status", "user_id", "status"),)

    user_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    plan_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("plans.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    period_start: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    period_end: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    external_event_id: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        unique=True,
    )


__all__ = ["PlanModel", "SubscriptionModel"]
