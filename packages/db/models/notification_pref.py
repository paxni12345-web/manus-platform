"""ORM model for per-user event x channel notification preferences.

Callers: notification_repo, notification dispatcher, and API notifications router.
Constraints: One row per user_id; matrix stored as JSONB.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import JSONB_VARIANT, ULID_TYPE, Base, TimestampMixin


class NotificationPrefModel(TimestampMixin, Base):
    """Per-user notification preference matrix."""

    __tablename__ = "notification_prefs"

    user_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    matrix: Mapped[dict[str, Any]] = mapped_column(
        JSONB_VARIANT, nullable=False, default=dict
    )


__all__ = ["NotificationPrefModel"]
