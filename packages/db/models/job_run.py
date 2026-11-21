"""ORM model for idempotent schedule job run execution records.

Callers: job_run_repo, scheduler loop, and API schedules router.
Constraints: UniqueConstraint(schedule_id, fired_at) prevents duplicate fires.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from packages.contracts.schedule import JobRunStatus
from packages.db.base import ULID_TYPE, Base, UlidPkMixin


class JobRunModel(UlidPkMixin, Base):
    """Idempotent execution log entry for a single schedule firing."""

    __tablename__ = "job_runs"
    __table_args__ = (
        UniqueConstraint(
            "schedule_id", "fired_at", name="uq_job_runs_schedule_fired_at"
        ),
    )

    schedule_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("schedules.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    task_id: Mapped[str | None] = mapped_column(
        ULID_TYPE,
        ForeignKey("tasks.id", ondelete="SET NULL"),
        nullable=True,
    )
    fired_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=JobRunStatus.pending.value,
        server_default=JobRunStatus.pending.value,
    )
    error: Mapped[str | None] = mapped_column(Text, nullable=True)


__all__ = ["JobRunModel"]
