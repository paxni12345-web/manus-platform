"""Ordered gapless task event stream merging DB backfill and Redis Pub/Sub.

Callers: apps.api.routers.tasks (SSE endpoint), integration and unit tests.
Constraints: Subscribes to Pub/Sub before DB backfill; slow clients use bounded queues.
"""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import AsyncIterator, Mapping, Sequence
from datetime import UTC, datetime
from typing import Any, Protocol, runtime_checkable

from apps.api.sse import DEFAULT_KEEPALIVE_SECONDS, with_keepalive
from packages.contracts.events.base import EventType
from packages.contracts.events.union import AnyEvent, parse_event

TERMINAL_EVENT_TYPES = frozenset(
    {EventType.task_done, EventType.task_failed, EventType.task_cancelled}
)
DEFAULT_BACKFILL_BATCH_SIZE = 200
DEFAULT_CLIENT_QUEUE_SIZE = 512


def task_events_channel(task_id: str) -> str:
    """Return canonical Redis Pub/Sub channel name for a task's live events."""
    return f"task:{task_id}:events"


@runtime_checkable
class EventReaderProtocol(Protocol):
    """Minimal repository interface compatible with EventRepository.list_since."""

    async def list_since(
        self, task_id: str, since_seq: int = 0, limit: int = 200
    ) -> Sequence[Any]: ...


@runtime_checkable
class AsyncPubSubSource(Protocol):
    """Minimal async Redis protocol needed for Pub/Sub subscription."""

    def pubsub(self, **kwargs: Any) -> Any: ...


def _normalize_ts(ts: Any) -> Any:
    """Attach UTC tzinfo to naive datetime values (e.g. SQLite rows)."""
    if isinstance(ts, datetime) and ts.tzinfo is None:
        return ts.replace(tzinfo=UTC)
    return ts


def row_to_event(row: Any) -> AnyEvent:
    """Convert an EventModel row, mapping, or BaseEvent into a validated AnyEvent."""
    if isinstance(row, Mapping):
        data = dict(row)
        if "ts" not in data and "created_at" in data:
            data["ts"] = data["created_at"]
        if "ts" in data:
            data["ts"] = _normalize_ts(data["ts"])
        return parse_event(data)
    if hasattr(row, "model_dump"):
        return parse_event(row.model_dump())
    ts = (
        getattr(row, "ts", None)
        or getattr(row, "created_at", None)
        or datetime.now(UTC)
    )
    return parse_event(
        {
            "id": str(row.id),
            "task_id": str(row.task_id),
            "seq": int(row.seq),
            "type": row.type,
            "ts": _normalize_ts(ts),
            "payload": dict(getattr(row, "payload", {}) or {}),
        }
    )


async def _drain_db_since(
    event_repo: EventReaderProtocol,
    task_id: str,
    since_seq: int,
    *,
    batch_size: int,
) -> list[AnyEvent]:
    collected: list[AnyEvent] = []
    cursor = max(0, since_seq)
    while True:
        rows = await event_repo.list_since(task_id, since_seq=cursor, limit=batch_size)
        if not rows:
            break
        batch = [row_to_event(row) for row in rows]
        collected.extend(batch)
        cursor = batch[-1].seq
        if len(rows) < batch_size:
            break
    return collected


async def _pump_pubsub(
    pubsub: Any,
    queue: asyncio.Queue[AnyEvent | BaseException | None],
    overflow_flag: list[bool],
) -> None:
    try:
        async for message in pubsub.listen():
            if not isinstance(message, Mapping):
                continue
            if message.get("type") not in ("message", b"message"):
                continue
            data = message.get("data")
            if data is None:
                continue
            raw_text = data.decode("utf-8") if isinstance(data, bytes) else str(data)
            event = parse_event(raw_text)
            if queue.full():
                overflow_flag[0] = True
                with contextlib.suppress(asyncio.QueueEmpty):
                    queue.get_nowait()
            queue.put_nowait(event)
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        with contextlib.suppress(asyncio.QueueFull):
            queue.put_nowait(exc)
    finally:
        with contextlib.suppress(asyncio.QueueFull):
            queue.put_nowait(None)


class EventStreamService:
    """Merges DB history and Redis Pub/Sub live events without gaps or duplicates."""

    def __init__(
        self,
        event_repo: EventReaderProtocol,
        redis_client: AsyncPubSubSource,
        *,
        backfill_batch_size: int = DEFAULT_BACKFILL_BATCH_SIZE,
        client_queue_size: int = DEFAULT_CLIENT_QUEUE_SIZE,
    ) -> None:
        self._repo = event_repo
        self._redis = redis_client
        self._batch_size = backfill_batch_size
        self._client_queue_size = client_queue_size

    async def stream_events(
        self,
        task_id: str,
        *,
        last_event_id: int = 0,
        stop_on_terminal: bool = True,
    ) -> AsyncIterator[AnyEvent]:
        """Yield ordered events from since_seq=last_event_id through completion."""
        channel = task_events_channel(task_id)
        pubsub = self._redis.pubsub(ignore_subscribe_messages=True)
        await pubsub.subscribe(channel)

        queue: asyncio.Queue[AnyEvent | BaseException | None] = asyncio.Queue(
            maxsize=self._client_queue_size
        )
        overflow_flag = [False]
        pump_task = asyncio.create_task(_pump_pubsub(pubsub, queue, overflow_flag))
        last_emitted = max(0, last_event_id)

        async def _catchup_from_db() -> list[AnyEvent]:
            return await _drain_db_since(
                self._repo, task_id, last_emitted, batch_size=self._batch_size
            )

        try:
            for event in await _catchup_from_db():
                if event.seq <= last_emitted:
                    continue
                last_emitted = event.seq
                yield event
                if stop_on_terminal and event.type in TERMINAL_EVENT_TYPES:
                    return

            while True:
                item = await queue.get()
                if item is None:
                    break
                if isinstance(item, BaseException):
                    raise item
                if item.seq <= last_emitted:
                    continue

                if overflow_flag[0] or item.seq > last_emitted + 1:
                    overflow_flag[0] = False
                    for gap_event in await _catchup_from_db():
                        if gap_event.seq <= last_emitted:
                            continue
                        last_emitted = gap_event.seq
                        yield gap_event
                        if stop_on_terminal and gap_event.type in TERMINAL_EVENT_TYPES:
                            return
                    if item.seq <= last_emitted:
                        continue

                last_emitted = item.seq
                yield item
                if stop_on_terminal and item.type in TERMINAL_EVENT_TYPES:
                    return
        finally:
            pump_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await pump_task
            with contextlib.suppress(Exception):
                await pubsub.unsubscribe(channel)
            close_fn = getattr(pubsub, "aclose", None) or getattr(pubsub, "close", None)
            if callable(close_fn):
                with contextlib.suppress(Exception):
                    await close_fn()

    def stream_sse(
        self,
        task_id: str,
        *,
        last_event_id: int = 0,
        keepalive_seconds: float = DEFAULT_KEEPALIVE_SECONDS,
        stop_on_terminal: bool = True,
    ) -> AsyncIterator[str]:
        """Yield formatted SSE wire frames with periodic keepalive heartbeats."""
        events = self.stream_events(
            task_id, last_event_id=last_event_id, stop_on_terminal=stop_on_terminal
        )
        return with_keepalive(events, keepalive_seconds=keepalive_seconds)


__all__ = [
    "AsyncPubSubSource",
    "DEFAULT_BACKFILL_BATCH_SIZE",
    "DEFAULT_CLIENT_QUEUE_SIZE",
    "EventReaderProtocol",
    "EventStreamService",
    "TERMINAL_EVENT_TYPES",
    "row_to_event",
    "task_events_channel",
]
