"""ORM model for the append-only task event log powering SSE and replay.

Callers: event_repo, SSE backfill queries, and replay service.
Constraints: Enforces UniqueConstraint('task_id', 'seq') and seq >= 1.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import JSONB_VARIANT, ULID_TYPE, Base, CreatedAtMixin, UlidPkMixin


class EventModel(UlidPkMixin, CreatedAtMixin, Base):
    """Append-only serialized event record ordered by atomic per-task sequence."""

    __tablename__ = "events"
    __table_args__ = (
        UniqueConstraint("task_id", "seq", name="uq_events_task_id_seq"),
        Index("ix_events_task_id_seq", "task_id", "seq"),
        CheckConstraint("seq >= 1", name="ck_events_seq_positive"),
    )

    task_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
    )
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(
        JSONB_VARIANT,
        nullable=False,
        default=dict,
    )


__all__ = ["EventModel"]
