"""Idempotent user notification service for ask_user, task_done, and task_failed events.

Callers: Worker event handlers, API task endpoints, and service unit tests.
Constraints: Deduplicates by idempotency key so duplicate events never re-send.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal, Protocol

from packages.contracts.common import new_ulid

NotificationTrigger = Literal["ask_user", "task_done", "task_failed"]
NotificationChannel = Literal["in_app", "web_push", "email"]

_TEMPLATES: dict[tuple[NotificationTrigger, str], tuple[str, str]] = {
    ("ask_user", "th"): (
        "งานต้องการข้อมูลเพิ่มเติม",
        "เอเจนต์กำลังรอคำตอบของคุณสำหรับงาน {title}",
    ),
    ("ask_user", "en"): (
        "Task requires your input",
        "The agent is waiting for your reply on task {title}.",
    ),
    ("task_done", "th"): (
        "งานเสร็จสมบูรณ์",
        "งาน {title} ดำเนินการเสร็จสิ้นแล้ว",
    ),
    ("task_done", "en"): (
        "Task completed",
        "Task {title} has finished successfully.",
    ),
    ("task_failed", "th"): (
        "งานล้มเหลว",
        "งาน {title} หยุดทำงานเนื่องจากเกิดข้อผิดพลาด",
    ),
    ("task_failed", "en"): (
        "Task failed",
        "Task {title} stopped due to an error.",
    ),
}


@dataclass(frozen=True, slots=True)
class NotificationMessage:
    """Rendered user notification ready for delivery across channels."""

    id: str
    user_id: str
    task_id: str
    trigger: NotificationTrigger
    title: str
    body: str
    channels: tuple[NotificationChannel, ...]
    idempotency_key: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class NotificationDeliveryResult:
    """Result of dispatching a NotificationMessage with idempotency status."""

    notification_id: str
    deduplicated: bool
    delivered_channels: tuple[NotificationChannel, ...]
    message: NotificationMessage


class NotificationTransport(Protocol):
    """Pluggable delivery transport for a notification channel."""

    async def send(
        self, channel: NotificationChannel, message: NotificationMessage
    ) -> bool: ...


class InMemoryNotificationTransport:
    """In-memory notification sink recording delivered messages for tests."""

    def __init__(self) -> None:
        self.sent: list[tuple[NotificationChannel, NotificationMessage]] = []

    async def send(
        self, channel: NotificationChannel, message: NotificationMessage
    ) -> bool:
        self.sent.append((channel, message))
        return True


class NotificationService:
    """Formats and dispatches user notifications with Redis/memory deduplication."""

    def __init__(
        self,
        *,
        redis_client: Any = None,
        transport: NotificationTransport | None = None,
        default_channels: Sequence[NotificationChannel] = ("in_app", "web_push"),
        dedup_ttl_seconds: int = 86_400,
    ) -> None:
        self._redis = redis_client
        self._transport: NotificationTransport = (
            transport or InMemoryNotificationTransport()
        )
        self._default_channels: tuple[NotificationChannel, ...] = tuple(
            default_channels
        )
        self._ttl = max(60, dedup_ttl_seconds)
        self._seen: dict[str, NotificationMessage] = {}

    async def _claim_idempotency(self, key: str, message: NotificationMessage) -> bool:
        full_key = f"manus:notify:dedup:{key}"
        if self._redis is not None:
            claimed = await self._redis.set(full_key, message.id, ex=self._ttl, nx=True)
            if claimed:
                self._seen[key] = message
            return bool(claimed)
        if key in self._seen:
            return False
        self._seen[key] = message
        return True

    async def notify(
        self,
        *,
        user_id: str,
        task_id: str,
        trigger: NotificationTrigger,
        task_title: str = "",
        detail: str | None = None,
        locale: str = "th",
        channels: Sequence[NotificationChannel] | None = None,
        idempotency_key: str | None = None,
    ) -> NotificationDeliveryResult:
        """Build and send a notification once per idempotency_key."""
        loc = "en" if locale == "en" else "th"
        tmpl_title, tmpl_body = _TEMPLATES[(trigger, loc)]
        clean_title = task_title.strip() or task_id
        body = (
            detail.strip()
            if detail and detail.strip()
            else tmpl_body.format(title=clean_title)
        )
        dedup_key = (
            idempotency_key.strip()
            if idempotency_key and idempotency_key.strip()
            else f"{user_id}:{task_id}:{trigger}"
        )
        chans = tuple(channels) if channels is not None else self._default_channels

        msg = NotificationMessage(
            id=new_ulid(),
            user_id=user_id,
            task_id=task_id,
            trigger=trigger,
            title=tmpl_title,
            body=body,
            channels=chans,
            idempotency_key=dedup_key,
            created_at=datetime.now(UTC),
        )

        if not await self._claim_idempotency(dedup_key, msg):
            prev = self._seen.get(dedup_key, msg)
            return NotificationDeliveryResult(
                notification_id=prev.id,
                deduplicated=True,
                delivered_channels=(),
                message=prev,
            )

        delivered: list[NotificationChannel] = []
        for ch in chans:
            if await self._transport.send(ch, msg):
                delivered.append(ch)

        return NotificationDeliveryResult(
            notification_id=msg.id,
            deduplicated=False,
            delivered_channels=tuple(delivered),
            message=msg,
        )


__all__ = [
    "InMemoryNotificationTransport",
    "NotificationChannel",
    "NotificationDeliveryResult",
    "NotificationMessage",
    "NotificationService",
    "NotificationTransport",
    "NotificationTrigger",
]
