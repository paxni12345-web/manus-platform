"""Redis Streams consumer-group adapter for worker task queues.

Callers: apps.worker.runner, apps.worker.queue.dead_letter, worker tests.
Constraints: Uses typed async Redis protocol; handles bytes/str decoding cleanly.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable

from packages.contracts.queue import QueueEnvelope

DEFAULT_STREAM_KEY = "manus:tasks"
DEFAULT_CONSUMER_GROUP = "manus-workers"
DEFAULT_BLOCK_MS = 2_000
DEFAULT_CLAIM_IDLE_MS = 45_000


@runtime_checkable
class AsyncStreamRedis(Protocol):
    """Minimal async Redis protocol required for Streams operations."""

    async def xadd(self, name: str, fields: dict[str, str], **kw: Any) -> Any: ...
    async def xgroup_create(
        self, name: str, groupname: str, id: str = "0", mkstream: bool = False
    ) -> Any: ...
    async def xreadgroup(
        self,
        groupname: str,
        consumername: str,
        streams: dict[str, str],
        count: int | None = None,
        block: int | None = None,
    ) -> Any: ...
    async def xack(self, name: str, groupname: str, *ids: str) -> Any: ...
    async def xautoclaim(
        self,
        name: str,
        groupname: str,
        consumername: str,
        min_idle_time: int,
        start_id: str = "0-0",
        count: int | None = None,
    ) -> Any: ...
    async def xpending(self, name: str, groupname: str) -> Any: ...
    async def xlen(self, name: str) -> int: ...


@dataclass(frozen=True, slots=True)
class StreamEntry:
    """Decoded queue message read or reclaimed from Redis Streams."""

    message_id: str
    envelope: QueueEnvelope
    raw_fields: dict[str, str]


def _decode_str(value: Any) -> str:
    return value.decode("utf-8") if isinstance(value, bytes) else str(value)


def normalize_stream_fields(fields: Mapping[Any, Any]) -> dict[str, str]:
    """Convert raw Redis field mapping (bytes or str) into str-to-str dict."""
    return {_decode_str(k): _decode_str(v) for k, v in fields.items()}


def encode_envelope_fields(envelope: QueueEnvelope) -> dict[str, str]:
    """Serialize a QueueEnvelope into flat Redis Stream entry fields."""
    return {
        "envelope": envelope.model_dump_json(),
        "task_id": envelope.task_id,
        "message_type": envelope.message_type.value,
        "idempotency_key": envelope.idempotency_key,
        "trace_id": envelope.trace_id,
        "attempt": str(envelope.attempt),
    }


def decode_envelope_fields(fields: Mapping[Any, Any]) -> QueueEnvelope:
    """Parse a QueueEnvelope from Redis Stream entry fields."""
    normalized = normalize_stream_fields(fields)
    if "envelope" in normalized:
        return QueueEnvelope.model_validate_json(normalized["envelope"])
    payload_raw = normalized.get("payload", "{}")
    payload = json.loads(payload_raw) if isinstance(payload_raw, str) else payload_raw
    return QueueEnvelope.model_validate(
        {
            "message_type": normalized["message_type"],
            "task_id": normalized["task_id"],
            "idempotency_key": normalized["idempotency_key"],
            "attempt": int(normalized.get("attempt", "1")),
            "trace_id": normalized["trace_id"],
            "payload": payload if isinstance(payload, dict) else {},
            "enqueued_at": normalized.get("enqueued_at") or None,
        }
    )


class RedisStreamConsumer:
    """Consumer-group reader, acknowledger, and stale-claim recoverer."""

    def __init__(
        self,
        redis_client: AsyncStreamRedis,
        *,
        stream_key: str = DEFAULT_STREAM_KEY,
        group_name: str = DEFAULT_CONSUMER_GROUP,
        consumer_name: str = "worker-1",
    ) -> None:
        self._redis = redis_client
        self._stream_key = stream_key
        self._group_name = group_name
        self._consumer_name = consumer_name

    @property
    def stream_key(self) -> str:
        """Configured Redis stream key."""
        return self._stream_key

    @property
    def group_name(self) -> str:
        """Configured Redis consumer group name."""
        return self._group_name

    @property
    def consumer_name(self) -> str:
        """Configured consumer identifier within the group."""
        return self._consumer_name

    async def ensure_group(self, *, start_id: str = "0") -> bool:
        """Create the consumer group idempotently with mkstream=True."""
        try:
            await self._redis.xgroup_create(
                self._stream_key, self._group_name, id=start_id, mkstream=True
            )
            return True
        except Exception as exc:
            if "BUSYGROUP" in str(exc).upper():
                return False
            raise

    async def enqueue(self, envelope: QueueEnvelope) -> str:
        """Append a QueueEnvelope directly to the stream and return its entry ID."""
        msg_id = await self._redis.xadd(
            self._stream_key, encode_envelope_fields(envelope)
        )
        return _decode_str(msg_id)

    async def read(
        self, *, count: int = 10, block_ms: int = DEFAULT_BLOCK_MS, start_id: str = ">"
    ) -> list[StreamEntry]:
        """Read pending or new messages via XREADGROUP, creating missing group."""
        args = (self._group_name, self._consumer_name, {self._stream_key: start_id})
        try:
            raw = await self._redis.xreadgroup(*args, count=count, block=block_ms)
        except Exception as exc:
            if "NOGROUP" not in str(exc).upper():
                raise
            await self.ensure_group()
            raw = await self._redis.xreadgroup(*args, count=count, block=block_ms)

        entries: list[StreamEntry] = []
        for _stream, messages in raw or ():
            entries.extend(self._parse_messages(messages))
        return entries

    async def ack(self, *message_ids: str) -> int:
        """Acknowledge processed message IDs via XACK."""
        if not message_ids:
            return 0
        return int(
            await self._redis.xack(self._stream_key, self._group_name, *message_ids)
        )

    async def claim_stale(
        self,
        *,
        min_idle_ms: int = DEFAULT_CLAIM_IDLE_MS,
        start_id: str = "0-0",
        count: int = 10,
    ) -> tuple[str, list[StreamEntry]]:
        """Reclaim idle pending messages from dead consumers using XAUTOCLAIM."""
        try:
            raw = await self._redis.xautoclaim(
                self._stream_key,
                self._group_name,
                self._consumer_name,
                min_idle_ms,
                start_id=start_id,
                count=count,
            )
        except Exception as exc:
            if "NOGROUP" not in str(exc).upper():
                raise
            await self.ensure_group()
            return ("0-0", [])
        if not raw:
            return ("0-0", [])
        messages = raw[1] if len(raw) > 1 else []
        return (_decode_str(raw[0]), self._parse_messages(messages))

    async def pending_count(self) -> int:
        """Return number of unacknowledged pending entries in the consumer group."""
        try:
            info = await self._redis.xpending(self._stream_key, self._group_name)
        except Exception as exc:
            if "NOGROUP" in str(exc).upper():
                return 0
            raise
        if isinstance(info, Mapping):
            return int(info.get("pending", 0))
        return int(info[0]) if isinstance(info, (list, tuple)) and info else 0

    async def stream_length(self) -> int:
        """Return total number of entries currently stored in the stream."""
        return int(await self._redis.xlen(self._stream_key))

    def _parse_messages(self, messages: Any) -> list[StreamEntry]:
        parsed: list[StreamEntry] = []
        for item in messages:
            if not item or len(item) < 2 or item[1] is None:
                continue
            normalized = normalize_stream_fields(item[1])
            parsed.append(
                StreamEntry(
                    _decode_str(item[0]), decode_envelope_fields(normalized), normalized
                )
            )
        return parsed
