"""ORM model for metadata-only channel message audit logs."""

from __future__ import annotations

from sqlalchemy import Index, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import Base, CreatedAtMixin, UlidPkMixin


class ChannelMessageLogModel(UlidPkMixin, CreatedAtMixin, Base):
    """Metadata-only log of channel inbound/outbound events (no message text)."""

    __tablename__ = "channel_message_log"
    __table_args__ = (
        Index("ix_channel_message_log_channel_created", "channel", "created_at"),
    )

    channel: Mapped[str] = mapped_column(String(32), nullable=False)
    direction: Mapped[str] = mapped_column(String(16), nullable=False)
    event_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="accepted")


__all__ = ["ChannelMessageLogModel"]
