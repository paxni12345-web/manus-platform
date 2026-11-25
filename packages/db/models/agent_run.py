"""ORM models for multi-agent execution runs and persisted blackboard entries."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from packages.contracts.multi import AgentRunStatus
from packages.db.base import MONEY_TYPE, ULID_TYPE, Base, TimestampMixin, UlidPkMixin


class AgentRunModel(UlidPkMixin, Base):
    """Persisted node in a multi-agent execution tree for a task."""

    __tablename__ = "agent_runs"
    __table_args__ = (
        Index("ix_agent_runs_task_id", "task_id"),
        Index("ix_agent_runs_parent_id", "parent_id"),
    )

    task_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
    )
    parent_id: Mapped[str | None] = mapped_column(
        ULID_TYPE,
        ForeignKey("agent_runs.id", ondelete="SET NULL"),
        nullable=True,
    )
    role: Mapped[str] = mapped_column(String(64), nullable=False)
    state: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=AgentRunStatus.pending.value,
        server_default=AgentRunStatus.pending.value,
    )
    cost: Mapped[Decimal] = mapped_column(
        MONEY_TYPE,
        nullable=False,
        default=Decimal("0"),
    )
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class BlackboardEntryModel(UlidPkMixin, TimestampMixin, Base):
    """Persisted versioned blackboard entry scoped to a task."""

    __tablename__ = "blackboard_entries"
    __table_args__ = (
        UniqueConstraint("task_id", "key", name="uq_blackboard_entries_task_key"),
        Index("ix_blackboard_entries_task_id", "task_id"),
    )

    task_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
    )
    key: Mapped[str] = mapped_column(String(128), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    author_role: Mapped[str] = mapped_column(String(64), nullable=False)
    value_ref: Mapped[str] = mapped_column(Text, nullable=False)


__all__ = ["AgentRunModel", "BlackboardEntryModel"]
