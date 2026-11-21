"""Multi-channel notification, preference matrix, and digest contracts.

Callers: packages/notifications, db notification_repo, API notifications router.
Constraints: dedupe_key is required and non-empty on every Notification.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from packages.contracts.common import JsonDict, UlidStr, UserId, UtcDateTime


class NotificationChannel(StrEnum):
    """Supported outbound notification delivery channels."""

    email = "email"
    webpush = "webpush"
    in_app = "in_app"
    slack = "slack"
    line = "line"
    webhook = "webhook"


class Notification(BaseModel):
    """Idempotent notification dispatch payload."""

    id: UlidStr | None = None
    user_id: UserId
    channel: NotificationChannel
    template: str = Field(min_length=1, max_length=128)
    payload: JsonDict = Field(default_factory=dict)
    dedupe_key: str = Field(min_length=1, max_length=255)
    read_at: UtcDateTime | None = None

    @field_validator("dedupe_key")
    @classmethod
    def _validate_non_blank_dedupe(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("dedupe_key must not be blank")
        return value.strip()


class NotificationPreference(BaseModel):
    """Per-user event x channel notification opt-in matrix."""

    user_id: UserId
    matrix: dict[str, dict[NotificationChannel, bool]] = Field(default_factory=dict)

    def is_channel_enabled(self, event_name: str, channel: NotificationChannel) -> bool:
        """Return whether channel is enabled for event_name (in_app defaults True)."""
        event_prefs = self.matrix.get(event_name)
        if event_prefs is None:
            return channel == NotificationChannel.in_app
        return event_prefs.get(channel, channel == NotificationChannel.in_app)


class DigestSpec(BaseModel):
    """Scheduled summary digest configuration for a user."""

    user_id: UserId
    channel: NotificationChannel = NotificationChannel.email
    frequency: Literal["daily", "weekly"] = "daily"
    hour_utc: int = Field(default=9, ge=0, le=23)
    enabled: bool = True


__all__ = [
    "DigestSpec",
    "Notification",
    "NotificationChannel",
    "NotificationPreference",
]
