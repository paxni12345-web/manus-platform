"""Redis Streams task queue publisher with idempotency dedup and trace propagation.

Callers: apps.api.routers.tasks, scripts.replay_task, service unit tests.
Constraints: Enqueues QueueEnvelope to manus:tasks without duplicating idempotency_key.
"""

from __future__ import annotations

import importlib
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol, runtime_checkable

from packages.contracts.common import JsonDict, TaskId
from packages.contracts.queue import QueueEnvelope, QueueMessageType

DEFAULT_STREAM_KEY = "manus:tasks"
DEFAULT_DEDUP_PREFIX = "manus:queue:dedup:"
DEFAULT_DEDUP_TTL_SECONDS = 86_400


@runtime_checkable
class AsyncQueuePublisherRedis(Protocol):
    """Minimal async Redis protocol required for idempotent stream publishing."""

    async def set(
        self,
        name: str,
        value: str,
        *,
        ex: int | None = None,
        nx: bool = False,
    ) -> Any: ...

    async def delete(self, *names: str) -> int: ...

    async def xadd(self, name: str, fields: dict[str, str], **kwargs: Any) -> Any: ...


@dataclass(frozen=True, slots=True)
class PublishResult:
    """Outcome of attempting to enqueue a QueueEnvelope onto Redis Streams."""

    stream_id: str | None
    deduplicated: bool
    envelope: QueueEnvelope


def _decode_str(value: Any) -> str:
    if isinstance(value, bytes):
        return value.decode("utf-8")
    return str(value)


def _resolve_trace_id(explicit: str | None = None) -> str:
    if explicit and explicit.strip():
        return explicit.strip()
    for mod_name, fn_names in (
        ("packages.observability.tracing", ("get_current_trace_id", "get_trace_id")),
        ("packages.observability.context", ("get_trace_id", "get_request_id")),
    ):
        try:
            mod = importlib.import_module(mod_name)
        except ImportError:
            continue
        for fn_name in fn_names:
            getter = getattr(mod, fn_name, None)
            if callable(getter):
                val = getter()
                if isinstance(val, str) and val.strip():
                    return val.strip()
    return uuid.uuid4().hex


def encode_queue_fields(envelope: QueueEnvelope) -> dict[str, str]:
    """Serialize a QueueEnvelope into Redis Stream entry fields."""
    return {
        "envelope": envelope.model_dump_json(),
        "task_id": envelope.task_id,
        "message_type": envelope.message_type.value,
        "idempotency_key": envelope.idempotency_key,
        "trace_id": envelope.trace_id,
        "attempt": str(envelope.attempt),
    }


class TaskQueuePublisher:
    """Publishes task envelopes onto Redis Streams manus:tasks with deduplication."""

    def __init__(
        self,
        redis_client: AsyncQueuePublisherRedis,
        *,
        stream_key: str = DEFAULT_STREAM_KEY,
        dedup_prefix: str = DEFAULT_DEDUP_PREFIX,
        dedup_ttl_seconds: int = DEFAULT_DEDUP_TTL_SECONDS,
        maxlen: int | None = None,
    ) -> None:
        if dedup_ttl_seconds <= 0:
            raise ValueError("dedup_ttl_seconds must be positive")
        self._redis = redis_client
        self._stream_key = stream_key
        self._dedup_prefix = dedup_prefix
        self._dedup_ttl_seconds = dedup_ttl_seconds
        self._maxlen = maxlen

    @property
    def stream_key(self) -> str:
        """Configured Redis Stream key."""
        return self._stream_key

    async def publish(
        self,
        envelope: QueueEnvelope,
        *,
        deduplicate: bool = True,
    ) -> PublishResult:
        """Publish QueueEnvelope onto Redis Streams unless already enqueued."""
        normalized = envelope.model_copy(
            update={
                "trace_id": _resolve_trace_id(envelope.trace_id),
                "enqueued_at": envelope.enqueued_at or datetime.now(UTC),
            }
        )
        dedup_key = f"{self._dedup_prefix}{normalized.idempotency_key}"

        if deduplicate:
            claimed = await self._redis.set(
                dedup_key,
                normalized.task_id,
                ex=self._dedup_ttl_seconds,
                nx=True,
            )
            if not claimed:
                return PublishResult(
                    stream_id=None,
                    deduplicated=True,
                    envelope=normalized,
                )

        fields = encode_queue_fields(normalized)
        try:
            if self._maxlen is not None:
                raw_id = await self._redis.xadd(
                    self._stream_key,
                    fields,
                    maxlen=self._maxlen,
                    approximate=True,
                )
            else:
                raw_id = await self._redis.xadd(self._stream_key, fields)
        except Exception:
            if deduplicate:
                await self._redis.delete(dedup_key)
            raise

        return PublishResult(
            stream_id=_decode_str(raw_id),
            deduplicated=False,
            envelope=normalized,
        )

    async def enqueue_task_run(
        self,
        task_id: TaskId,
        *,
        idempotency_key: str | None = None,
        trace_id: str | None = None,
        payload: JsonDict | None = None,
        deduplicate: bool = True,
    ) -> PublishResult:
        """Build and enqueue a task.run QueueEnvelope."""
        envelope = QueueEnvelope(
            message_type=QueueMessageType.task_run,
            task_id=task_id,
            idempotency_key=idempotency_key or f"task.run:{task_id}:1",
            attempt=1,
            trace_id=_resolve_trace_id(trace_id),
            payload=dict(payload or {}),
            enqueued_at=datetime.now(UTC),
        )
        return await self.publish(envelope, deduplicate=deduplicate)

    async def enqueue_task_cancel(
        self,
        task_id: TaskId,
        *,
        reason: str = "user_requested",
        idempotency_key: str | None = None,
        trace_id: str | None = None,
        deduplicate: bool = True,
    ) -> PublishResult:
        """Build and enqueue a task.cancel QueueEnvelope."""
        envelope = QueueEnvelope(
            message_type=QueueMessageType.task_cancel,
            task_id=task_id,
            idempotency_key=idempotency_key or f"task.cancel:{task_id}:{reason}",
            attempt=1,
            trace_id=_resolve_trace_id(trace_id),
            payload={"reason": reason},
            enqueued_at=datetime.now(UTC),
        )
        return await self.publish(envelope, deduplicate=deduplicate)

    async def enqueue_task_resume(
        self,
        task_id: TaskId,
        *,
        attempt: int = 1,
        idempotency_key: str | None = None,
        trace_id: str | None = None,
        payload: JsonDict | None = None,
        deduplicate: bool = True,
    ) -> PublishResult:
        """Build and enqueue a task.resume QueueEnvelope."""
        envelope = QueueEnvelope(
            message_type=QueueMessageType.task_resume,
            task_id=task_id,
            idempotency_key=idempotency_key or f"task.resume:{task_id}:{attempt}",
            attempt=attempt,
            trace_id=_resolve_trace_id(trace_id),
            payload=dict(payload or {}),
            enqueued_at=datetime.now(UTC),
        )
        return await self.publish(envelope, deduplicate=deduplicate)


__all__ = [
    "AsyncQueuePublisherRedis",
    "DEFAULT_DEDUP_PREFIX",
    "DEFAULT_DEDUP_TTL_SECONDS",
    "DEFAULT_STREAM_KEY",
    "PublishResult",
    "TaskQueuePublisher",
    "encode_queue_fields",
]
