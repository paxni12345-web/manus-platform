"""ORM model for voice session transcript utterances and retention."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from packages.contracts.common import utc_now
from packages.db.base import ULID_TYPE, Base, CreatedAtMixin, UlidPkMixin


class TranscriptModel(UlidPkMixin, CreatedAtMixin, Base):
    """Persisted STT/diarized utterance belonging to a voice session."""

    __tablename__ = "transcripts"

    session_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("voice_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    speaker: Mapped[str] = mapped_column(String(64), nullable=False, default="user")
    ts: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, index=True
    )
    text: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    retention_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )


__all__ = ["TranscriptModel"]
