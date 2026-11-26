"""ORM models for interactive GUI agent sessions and recorded steps.

Callers: GuiSessionRepository, gui_service, gui_worker, and Alembic 0021.
Constraints: Stores masked_screenshot_key only; never raw unmasked credentials.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.contracts.common import utc_now
from packages.contracts.gui import GuiEnvKind, GuiSessionState
from packages.db.base import (
    JSONB_VARIANT,
    ULID_TYPE,
    Base,
    CreatedAtMixin,
    UlidPkMixin,
)


class GuiSessionModel(UlidPkMixin, Base):
    """Persistent GUI runtime session attached to an agent task."""

    __tablename__ = "gui_sessions"
    __table_args__ = (Index("ix_gui_sessions_task_id", "task_id"),)

    task_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        default="",
        index=True,
    )
    env_kind: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=GuiEnvKind.linux_desktop.value,
        server_default=GuiEnvKind.linux_desktop.value,
    )
    state: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=GuiSessionState.starting.value,
        server_default=GuiSessionState.starting.value,
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    recording_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    takeover_reason: Mapped[str | None] = mapped_column(String(32), nullable=True)


class GuiStepModel(UlidPkMixin, CreatedAtMixin, Base):
    """Single recorded GUI action step with masked screenshot reference."""

    __tablename__ = "gui_steps"
    __table_args__ = (
        Index("ix_gui_steps_session_step", "session_id", "step_index", unique=True),
    )

    session_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("gui_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    step_index: Mapped[int] = mapped_column(Integer, nullable=False)
    action: Mapped[dict[str, Any]] = mapped_column(
        JSONB_VARIANT,
        nullable=False,
        default=dict,
    )
    ok: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    masked_screenshot_key: Mapped[str | None] = mapped_column(
        String(512), nullable=True
    )


__all__ = ["GuiSessionModel", "GuiStepModel"]
