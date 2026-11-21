"""ORM model for autonomous agent tasks, Cost Guard budgets, and lifecycle tracking.

Callers: task_repo, API task endpoints, worker runner, and crash recovery queries.
Constraints: Indexes (user_id, created_at desc) & (status); Numeric(12, 6) USD.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    desc,
)
from sqlalchemy.orm import Mapped, mapped_column

from packages.contracts.task import TaskMode, TaskStatus
from packages.db.base import MONEY_TYPE, ULID_TYPE, Base, CreatedAtMixin, UlidPkMixin


class TaskModel(UlidPkMixin, CreatedAtMixin, Base):
    """Persistent task entity with budgets, spend tracking, and heartbeat."""

    __tablename__ = "tasks"
    __table_args__ = (
        Index("ix_tasks_user_id_created_at_desc", "user_id", desc("created_at")),
        Index("ix_tasks_status", "status"),
        CheckConstraint("budget_usd > 0", name="ck_tasks_budget_usd_positive"),
        CheckConstraint("budget_max_steps > 0", name="ck_tasks_budget_steps_positive"),
        CheckConstraint(
            "budget_max_seconds > 0", name="ck_tasks_budget_seconds_positive"
        ),
        CheckConstraint("spent_usd >= 0", name="ck_tasks_spent_usd_non_negative"),
    )

    user_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    mode: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=TaskMode.fast.value,
        server_default=TaskMode.fast.value,
    )
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=TaskStatus.queued.value,
        server_default=TaskStatus.queued.value,
    )
    budget_usd: Mapped[Decimal] = mapped_column(
        MONEY_TYPE,
        nullable=False,
        default=Decimal("1.00"),
    )
    budget_max_steps: Mapped[int] = mapped_column(Integer, nullable=False, default=80)
    budget_max_seconds: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1800
    )
    spent_usd: Mapped[Decimal] = mapped_column(
        MONEY_TYPE,
        nullable=False,
        default=Decimal("0"),
    )
    sandbox_id: Mapped[str | None] = mapped_column(ULID_TYPE, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_heartbeat_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    share_token_hash: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        unique=True,
    )
    org_id: Mapped[str | None] = mapped_column(ULID_TYPE, nullable=True, index=True)
    template_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    schedule_id: Mapped[str | None] = mapped_column(ULID_TYPE, nullable=True)
    trigger_id: Mapped[str | None] = mapped_column(ULID_TYPE, nullable=True)
    parent_task_id: Mapped[str | None] = mapped_column(ULID_TYPE, nullable=True)


__all__ = ["TaskModel"]
