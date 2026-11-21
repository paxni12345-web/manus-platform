"""ORM model for idempotent user notifications across delivery channels.

Callers: notification_repo, notification dispatcher, and API notifications router.
Constraints: UniqueConstraint(user_id, channel, dedupe_key) prevents duplicate sends.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import JSONB_VARIANT, ULID_TYPE, Base, CreatedAtMixin, UlidPkMixin


class NotificationModel(UlidPkMixin, CreatedAtMixin, Base):
    """Queued or delivered user notification with deduplication key."""

    __tablename__ = "notifications"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "channel",
            "dedupe_key",
            name="uq_notifications_user_channel_dedupe",
        ),
        Index("ix_notifications_user_unread", "user_id", "read_at"),
    )

    user_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    channel: Mapped[str] = mapped_column(String(32), nullable=False)
    template: Mapped[str] = mapped_column(String(128), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(
        JSONB_VARIANT, nullable=False, default=dict
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending", server_default="pending"
    )
    dedupe_key: Mapped[str] = mapped_column(String(255), nullable=False)
    read_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


__all__ = ["NotificationModel"]
