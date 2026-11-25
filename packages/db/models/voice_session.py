"""ORM model for duplex realtime voice sessions and consent state."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.contracts.common import utc_now
from packages.db.base import JSONB_VARIANT, ULID_TYPE, Base, CreatedAtMixin, UlidPkMixin


class VoiceSessionModel(UlidPkMixin, CreatedAtMixin, Base):
    """Persisted realtime voice session with explicit recording consent metadata."""

    __tablename__ = "voice_sessions"

    task_id: Mapped[str] = mapped_column(ULID_TYPE, nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(ULID_TYPE, nullable=False, index=True)
    channel: Mapped[str] = mapped_column(
        String(64), nullable=False, default="web_webrtc"
    )
    lang: Mapped[str] = mapped_column(String(16), nullable=False, default="th")
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    consent_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB_VARIANT, nullable=False, default=dict
    )


__all__ = ["VoiceSessionModel"]
