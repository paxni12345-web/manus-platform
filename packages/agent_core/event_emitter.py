"""Atomic event persistence via EventRepository and ordered Redis Pub/Sub dispatch.

Callers: Agent loop, step_runner, budget tracker, tools, and runtime lifecycle.
Constraints: Implements EventEmitterPort; preserves seq order; non-blocking Pub/Sub.
"""

from __future__ import annotations

import asyncio
import contextlib
import importlib
import logging
from collections.abc import Callable
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any, Protocol, Self, cast, runtime_checkable

from packages.contracts.common import JsonDict, TaskId, new_event_id, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.events.base import EventType
from packages.contracts.events.union import AnyEvent, parse_event
from packages.contracts.tool import EventEmitterPort
from packages.security.secret_scrubber import scrub_structure

logger = logging.getLogger(__name__)
_AnyKw = dict[str, Any]


def event_channel(task_id: TaskId | str) -> str:
    """Return canonical Redis Pub/Sub live event channel for task_id."""
    return f"task:{task_id}:events"


class EventEmitError(AppError):
    """Raised when durable event append fails during event emission."""

    def __init__(self, message: str, *, task_id: str, event_type: str) -> None:
        info = {"task_id": task_id, "event_type": event_type}
        super().__init__(
            ErrorCode.INTERNAL_ERROR, message, details=info, retryable=False
        )


@runtime_checkable
class EventRepoPort(Protocol):
    """Structural repository port matching EventRepository.append."""

    async def append(
        self,
        *,
        task_id: str,
        event_type: EventType | str,
        payload: _AnyKw,
        event_id: str | None = None,
        created_at: datetime | None = None,
    ) -> Any: ...


@runtime_checkable
class EventUowPort(Protocol):
    """Structural UnitOfWork port exposing EventRepoPort as .events."""

    async def __aenter__(self) -> Self: ...
    async def __aexit__(self, *exc: object) -> None: ...
    @property
    def events(self) -> EventRepoPort: ...


@runtime_checkable
class RedisPublishPort(Protocol):
    """Minimal async Redis publisher port."""

    async def publish(self, channel: str, message: str | bytes) -> Any: ...


class InMemoryEventRepo:
    """In-memory EventRepoPort preserving per-task monotonic sequence numbering."""

    def __init__(self) -> None:
        self.events: list[SimpleNamespace] = []
        self._seqs: dict[str, int] = {}

    async def append(
        self,
        *,
        task_id: str,
        event_type: EventType | str,
        payload: _AnyKw,
        event_id: str | None = None,
        created_at: datetime | None = None,
    ) -> SimpleNamespace:
        """Append an event row with monotonically increasing seq for task_id."""
        seq = self._seqs.get(task_id, 0) + 1
        self._seqs[task_id] = seq
        et = event_type.value if isinstance(event_type, EventType) else event_type
        eid, ts = event_id or new_event_id(), created_at or utc_now()
        row = SimpleNamespace(id=eid, task_id=task_id, seq=seq, type=et)
        row.payload, row.created_at = dict(payload), ts
        self.events.append(row)
        return row


def _row_to_event(row: Any) -> AnyEvent:
    ts = getattr(row, "ts", None) or getattr(row, "created_at", None) or utc_now()
    if isinstance(ts, datetime) and ts.tzinfo is None:
        ts = ts.replace(tzinfo=UTC)
    data: dict[str, Any] = {"id": str(row.id), "task_id": str(row.task_id)}
    data.update({"seq": int(row.seq), "type": row.type, "ts": ts})
    data["payload"] = dict(row.payload)
    return parse_event(data)


class EventEmitter(EventEmitterPort):
    """Durable EventEmitterPort with per-task seq locking and safe Redis publish."""

    def __init__(
        self,
        *,
        event_repo: EventRepoPort | None = None,
        uow_factory: Callable[[], EventUowPort] | None = None,
        redis_client: RedisPublishPort | None = None,
        scrub_secrets: bool = True,
        publish_timeout_s: float = 0.25,
        background_publish: bool = False,
        max_queue_size: int = 256,
    ) -> None:
        self._repo = event_repo
        self._uow_factory = uow_factory
        self._redis = redis_client
        self._scrub_secrets = scrub_secrets
        self._publish_timeout_s = publish_timeout_s
        self._background_publish = background_publish
        self._task_locks: dict[str, asyncio.Lock] = {}
        q: asyncio.Queue[tuple[str, str] | None] = asyncio.Queue(maxsize=max_queue_size)
        self._queue = q
        self._worker: asyncio.Task[None] | None = None
        self.published_count = self.failed_publish_count = self.dropped_count = 0

    async def _append_durable(
        self, task_id: str, event_type: EventType | str, payload: _AnyKw
    ) -> AnyEvent:
        eid = new_event_id()
        try:
            if self._repo is not None:
                row = await self._repo.append(
                    task_id=task_id,
                    event_type=event_type,
                    payload=payload,
                    event_id=eid,
                )
            else:
                uow_cls = importlib.import_module("packages.db").UnitOfWork
                factory = self._uow_factory or cast(
                    "Callable[[], EventUowPort]", uow_cls
                )
                async with factory() as uow:
                    row = await uow.events.append(
                        task_id=task_id,
                        event_type=event_type,
                        payload=payload,
                        event_id=eid,
                    )
            return _row_to_event(row)
        except Exception as exc:
            et = event_type.value if isinstance(event_type, EventType) else event_type
            msg = f"Failed to append {et!r} for task {task_id!r}: {exc}"
            raise EventEmitError(msg, task_id=task_id, event_type=et) from exc

    async def _publish_now(self, channel: str, body: str) -> None:
        if self._redis is None:
            return
        try:
            pub = self._redis.publish(channel, body)
            await asyncio.wait_for(pub, timeout=self._publish_timeout_s)
            self.published_count += 1
        except Exception as exc:
            self.failed_publish_count += 1
            logger.warning("Redis publish skipped for %s: %s", channel, exc)

    async def _publish_loop(self) -> None:
        while (item := await self._queue.get()) is not None:
            try:
                await self._publish_now(item[0], item[1])
            finally:
                self._queue.task_done()
        self._queue.task_done()

    def _enqueue_publish(self, channel: str, body: str) -> None:
        if self._redis is None:
            return
        if self._worker is None or self._worker.done():
            self._worker = asyncio.create_task(self._publish_loop())
        try:
            self._queue.put_nowait((channel, body))
        except asyncio.QueueFull:
            self.dropped_count += 1
            logger.warning("Redis publish queue full; dropped event on %s", channel)

    async def emit_event(
        self, task_id: TaskId | str, event_type: EventType | str, payload: JsonDict
    ) -> AnyEvent:
        """Persist event atomically, publish to Redis in seq order, return AnyEvent."""
        tid, raw = str(task_id), dict(payload)
        clean = cast("_AnyKw", scrub_structure(raw)) if self._scrub_secrets else raw
        async with self._task_locks.setdefault(tid, asyncio.Lock()):
            event = await self._append_durable(tid, event_type, clean)
            frame, channel = event.model_dump_json(), event_channel(tid)
            if self._background_publish:
                self._enqueue_publish(channel, frame)
            else:
                await self._publish_now(channel, frame)
        return event

    async def emit(
        self, task_id: TaskId, event_type: EventType, payload: JsonDict
    ) -> None:
        """Emit a task event satisfying EventEmitterPort."""
        await self.emit_event(task_id, event_type, payload)

    async def flush(self, *, wait_s: float | None = 5.0) -> None:
        """Wait until all queued background Pub/Sub publishes complete."""
        if self._worker is not None:
            await asyncio.wait_for(self._queue.join(), timeout=wait_s)

    async def close(self) -> None:
        """Drain queued publishes and stop the background publisher worker."""
        if self._worker is None:
            return
        with contextlib.suppress(Exception):
            await self.flush(wait_s=1.0)
        if not self._worker.done():
            with contextlib.suppress(asyncio.QueueFull):
                self._queue.put_nowait(None)
            await asyncio.gather(self._worker, return_exceptions=True)
        self._worker = None


__all__ = [
    "EventEmitError",
    "EventEmitter",
    "EventRepoPort",
    "EventUowPort",
    "InMemoryEventRepo",
    "RedisPublishPort",
    "event_channel",
]
