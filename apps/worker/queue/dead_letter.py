"""Dead-letter queue publisher, inspector, and replay helper for worker queues.

Callers: apps.worker.runner, apps/scripts/replay_task, operator CLI/tests.
Constraints: Routes poison/exceeded-retry envelopes to manus:tasks:dlq with metadata.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol, runtime_checkable

from apps.worker.queue.redis_streams import (
    DEFAULT_STREAM_KEY,
    decode_envelope_fields,
    encode_envelope_fields,
    normalize_stream_fields,
)
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.queue import QueueEnvelope

DEFAULT_DLQ_STREAM_KEY = "manus:tasks:dlq"


@runtime_checkable
class AsyncDlqRedis(Protocol):
    """Minimal async Redis protocol required for DLQ stream operations."""

    async def xadd(self, name: str, fields: dict[str, str], **kwargs: Any) -> Any: ...

    async def xrange(
        self,
        name: str,
        min: str = "-",
        max: str = "+",
        count: int | None = None,
    ) -> Any: ...

    async def xdel(self, name: str, *ids: str) -> Any: ...

    async def xlen(self, name: str) -> int: ...


@dataclass(frozen=True, slots=True)
class DeadLetterEntry:
    """Structured record stored in the dead-letter Redis Stream."""

    dlq_id: str
    original_message_id: str
    envelope: QueueEnvelope
    reason: str
    error_code: str | None
    failed_at: datetime
    attempts: int
    consumer: str | None = None


def _decode_str(value: Any) -> str:
    if isinstance(value, bytes):
        return value.decode("utf-8")
    return str(value)


def _parse_dlq_record(dlq_id: str, raw_fields: Mapping[Any, Any]) -> DeadLetterEntry:
    fields = normalize_stream_fields(raw_fields)
    envelope = decode_envelope_fields(fields)
    failed_at_raw = fields.get("failed_at")
    failed_at = (
        datetime.fromisoformat(failed_at_raw) if failed_at_raw else datetime.now(UTC)
    )
    return DeadLetterEntry(
        dlq_id=dlq_id,
        original_message_id=fields.get("original_message_id", ""),
        envelope=envelope,
        reason=fields.get("reason", "unknown"),
        error_code=fields.get("error_code") or None,
        failed_at=failed_at,
        attempts=int(fields.get("attempts", str(envelope.attempt))),
        consumer=fields.get("consumer") or None,
    )


class DeadLetterQueue:
    """Manages dead-letter routing, inspection, replay, and cleanup."""

    def __init__(
        self,
        redis_client: AsyncDlqRedis,
        *,
        dlq_stream_key: str = DEFAULT_DLQ_STREAM_KEY,
        source_stream_key: str = DEFAULT_STREAM_KEY,
    ) -> None:
        self._redis = redis_client
        self._dlq_stream_key = dlq_stream_key
        self._source_stream_key = source_stream_key

    @property
    def dlq_stream_key(self) -> str:
        """Configured Redis dead-letter stream key."""
        return self._dlq_stream_key

    async def send_to_dlq(
        self,
        envelope: QueueEnvelope,
        *,
        original_message_id: str,
        reason: str,
        error_code: str | None = None,
        attempts: int | None = None,
        consumer: str | None = None,
        ack_group: str | None = None,
    ) -> str:
        """Append failed envelope with diagnostic metadata to the DLQ stream."""
        fields = encode_envelope_fields(envelope)
        fields.update(
            {
                "original_message_id": original_message_id,
                "reason": reason[:512],
                "error_code": error_code or "",
                "failed_at": datetime.now(UTC).isoformat(),
                "attempts": str(attempts if attempts is not None else envelope.attempt),
                "consumer": consumer or "",
            }
        )
        dlq_id = await self._redis.xadd(self._dlq_stream_key, fields)

        if ack_group and original_message_id:
            xack = getattr(self._redis, "xack", None)
            if xack is not None:
                await xack(self._source_stream_key, ack_group, original_message_id)

        return _decode_str(dlq_id)

    async def list_entries(
        self,
        *,
        count: int = 50,
        start: str = "-",
        end: str = "+",
    ) -> list[DeadLetterEntry]:
        """List entries currently sitting in the dead-letter stream."""
        raw = await self._redis.xrange(
            self._dlq_stream_key,
            min=start,
            max=end,
            count=count,
        )
        entries: list[DeadLetterEntry] = []
        for item in raw:
            if not item or len(item) < 2 or item[1] is None:
                continue
            entries.append(_parse_dlq_record(_decode_str(item[0]), item[1]))
        return entries

    async def get_entry(self, dlq_id: str) -> DeadLetterEntry | None:
        """Fetch a single entry by its DLQ stream ID."""
        raw = await self._redis.xrange(
            self._dlq_stream_key, min=dlq_id, max=dlq_id, count=1
        )
        for item in raw:
            if (
                item
                and len(item) >= 2
                and item[1] is not None
                and _decode_str(item[0]) == dlq_id
            ):
                return _parse_dlq_record(dlq_id, item[1])
        return None

    async def replay(
        self,
        dlq_id: str,
        *,
        target_stream_key: str | None = None,
        delete_from_dlq: bool = True,
        reset_attempt: bool = False,
        new_idempotency_key: str | None = None,
    ) -> str:
        """Re-enqueue a DLQ entry onto the live task stream and return new stream ID."""
        entry = await self.get_entry(dlq_id)
        if entry is None:
            raise AppError(
                ErrorCode.NOT_FOUND_TASK,
                f"Dead-letter entry {dlq_id!r} was not found.",
                details={"dlq_id": dlq_id},
            )

        next_attempt = 1 if reset_attempt else entry.envelope.attempt + 1
        replayed_envelope = entry.envelope.model_copy(
            update={
                "attempt": next_attempt,
                "idempotency_key": new_idempotency_key
                or f"{entry.envelope.idempotency_key}:replay:{dlq_id}",
                "enqueued_at": datetime.now(UTC),
            }
        )
        dest_stream = target_stream_key or self._source_stream_key
        new_stream_id = await self._redis.xadd(
            dest_stream,
            encode_envelope_fields(replayed_envelope),
        )
        if delete_from_dlq:
            await self._redis.xdel(self._dlq_stream_key, dlq_id)
        return _decode_str(new_stream_id)

    async def purge(self, *dlq_ids: str) -> int:
        """Remove specific DLQ entries without replaying them."""
        if not dlq_ids:
            return 0
        deleted = await self._redis.xdel(self._dlq_stream_key, *dlq_ids)
        return int(deleted)

    async def count(self) -> int:
        """Return total number of messages in the dead-letter stream."""
        return int(await self._redis.xlen(self._dlq_stream_key))


__all__ = [
    "AsyncDlqRedis",
    "DEFAULT_DLQ_STREAM_KEY",
    "DeadLetterEntry",
    "DeadLetterQueue",
]
