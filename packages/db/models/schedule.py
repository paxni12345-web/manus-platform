"""ORM model for recurring and one-time scheduled tasks.

Callers: schedule_repo, scheduler loop, and API schedules router.
Constraints: Partial/composite index on (enabled, next_run_at) for due polling.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from packages.contracts.schedule import MisfirePolicy
from packages.db.base import ULID_TYPE, Base, CreatedAtMixin, UlidPkMixin


class ScheduleModel(UlidPkMixin, CreatedAtMixin, Base):
    """Persistent task schedule with cron/interval/once expression and next_run_at."""

    __tablename__ = "schedules"
    __table_args__ = (
        Index("ix_schedules_due", "enabled", "next_run_at"),
        Index("ix_schedules_owner", "owner_type", "owner_id"),
    )

    owner_type: Mapped[str] = mapped_column(
        String(16), nullable=False, default="user", server_default="user"
    )
    owner_id: Mapped[str] = mapped_column(ULID_TYPE, nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    expr: Mapped[str] = mapped_column(String(128), nullable=False)
    timezone: Mapped[str] = mapped_column(
        String(64), nullable=False, default="UTC", server_default="UTC"
    )
    prompt: Mapped[str | None] = mapped_column(Text, nullable=True)
    template_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    misfire_policy: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=MisfirePolicy.skip.value,
        server_default=MisfirePolicy.skip.value,
    )
    max_concurrent: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default="1"
    )
    next_run_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )


__all__ = ["ScheduleModel"]
