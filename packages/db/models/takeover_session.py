"""ORM model for live human-in-the-loop browser takeover sessions.

Callers: takeover_repo, API takeover router/WS, and worker runtime.
Constraints: Tracks state transitions requested->active->released|expired.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.contracts.common import utc_now
from packages.contracts.takeover import TakeoverState
from packages.db.base import ULID_TYPE, Base, UlidPkMixin


class TakeoverSessionModel(UlidPkMixin, Base):
    """Audit and state record for a browser takeover request on a task."""

    __tablename__ = "takeover_sessions"
    __table_args__ = (Index("ix_takeover_sessions_task_state", "task_id", "state"),)

    task_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
    )
    reason: Mapped[str] = mapped_column(String(32), nullable=False)
    state: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=TakeoverState.requested.value,
        server_default=TakeoverState.requested.value,
    )
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    activated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    released_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    by_user: Mapped[str | None] = mapped_column(
        ULID_TYPE,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )


__all__ = ["TakeoverSessionModel"]
