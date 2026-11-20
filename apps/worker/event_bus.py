"""Redis Pub/Sub event bus for task events and cancellation signals.

Callers: apps.worker.runner, apps.api.services.event_stream, worker unit tests.
Constraints: Uses task:{task_id}:events and task:{task_id}:cancel channel names.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Mapping
from datetime import UTC, datetime
from typing import Any, Protocol, runtime_checkable

from packages.contracts.events.base import BaseEvent
from packages.contracts.events.union import AnyEvent, parse_event


def task_events_channel(task_id: str) -> str:
    """Return Redis Pub/Sub channel name for task lifecycle/execution events."""
    cleaned = task_id.strip()
    if not cleaned:
        raise ValueError("task_id must not be empty")
    return f"task:{cleaned}:events"


def task_cancel_channel(task_id: str) -> str:
    """Return Redis Pub/Sub channel name for cooperative task cancellation signals."""
    cleaned = task_id.strip()
    if not cleaned:
        raise ValueError("task_id must not be empty")
    return f"task:{cleaned}:cancel"


@runtime_checkable
class AsyncPubSubRedis(Protocol):
    """Minimal async Redis protocol required for Pub/Sub publishing and subscribing."""

    async def publish(self, channel: str, message: str) -> int: ...

    def pubsub(self, **kwargs: Any) -> Any: ...


def _decode_str(value: Any) -> str:
    if isinstance(value, bytes):
        return value.decode("utf-8")
    return str(value)


class WorkerEventBus:
    """Publishes typed task events and cancel signals over Redis Pub/Sub."""

    def __init__(self, redis_client: AsyncPubSubRedis) -> None:
        self._redis = redis_client

    async def publish_event(self, event: BaseEvent) -> int:
        """Serialize and publish a typed event to task:{task_id}:events."""
        channel = task_events_channel(event.task_id)
        return int(await self._redis.publish(channel, event.model_dump_json()))

    async def publish_raw_event(
        self, task_id: str, payload: Mapping[str, Any] | str
    ) -> int:
        """Validate/normalize a raw event mapping or JSON string and publish it."""
        event = parse_event(payload)
        if event.task_id != task_id:
            msg = (
                f"Event task_id {event.task_id!r} does not match "
                f"channel task_id {task_id!r}"
            )
            raise ValueError(msg)
        return await self.publish_event(event)

    async def publish_cancel(
        self,
        task_id: str,
        *,
        reason: str = "user_requested",
        requested_by: str | None = None,
    ) -> int:
        """Publish a cooperative cancellation notification to task:{task_id}:cancel."""
        channel = task_cancel_channel(task_id)
        body = json.dumps(
            {
                "task_id": task_id,
                "reason": reason,
                "requested_by": requested_by,
                "ts": datetime.now(UTC).isoformat(),
            }
        )
        return int(await self._redis.publish(channel, body))

    async def subscribe_events(self, task_id: str) -> AsyncIterator[AnyEvent]:
        """Yield parsed live events from task:{task_id}:events in arrival order."""
        channel = task_events_channel(task_id)
        pubsub = self._redis.pubsub(ignore_subscribe_messages=True)
        await pubsub.subscribe(channel)
        try:
            async for message in pubsub.listen():
                if not isinstance(message, Mapping):
                    continue
                if message.get("type") not in ("message", b"message"):
                    continue
                data = message.get("data")
                if data is None:
                    continue
                yield parse_event(_decode_str(data))
        finally:
            try:
                await pubsub.unsubscribe(channel)
            finally:
                close_fn = getattr(pubsub, "aclose", None) or getattr(
                    pubsub, "close", None
                )
                if callable(close_fn):
                    await close_fn()

    async def subscribe_cancel(self, task_id: str) -> AsyncIterator[dict[str, Any]]:
        """Yield decoded cancellation control payloads from task:{task_id}:cancel."""
        channel = task_cancel_channel(task_id)
        pubsub = self._redis.pubsub(ignore_subscribe_messages=True)
        await pubsub.subscribe(channel)
        try:
            async for message in pubsub.listen():
                if not isinstance(message, Mapping):
                    continue
                if message.get("type") not in ("message", b"message"):
                    continue
                data = message.get("data")
                if data is None:
                    continue
                parsed = json.loads(_decode_str(data))
                if isinstance(parsed, dict):
                    yield parsed
        finally:
            try:
                await pubsub.unsubscribe(channel)
            finally:
                close_fn = getattr(pubsub, "aclose", None) or getattr(
                    pubsub, "close", None
                )
                if callable(close_fn):
                    await close_fn()


__all__ = [
    "AsyncPubSubRedis",
    "WorkerEventBus",
    "task_cancel_channel",
    "task_events_channel",
]
