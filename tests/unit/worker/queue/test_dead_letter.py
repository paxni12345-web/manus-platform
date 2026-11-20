"""Unit tests for apps.worker.queue.dead_letter DLQ routing, inspection, and replay.

Verifies poison message routing to manus:tasks:dlq with diagnostic metadata, source
stream XACK on DLQ routing, listing/fetching entries, replay to live stream, and purge.
"""

from __future__ import annotations

from typing import Any

import fakeredis.aioredis
import pytest

from apps.worker.queue.dead_letter import DEFAULT_DLQ_STREAM_KEY, DeadLetterQueue
from apps.worker.queue.redis_streams import DEFAULT_STREAM_KEY, RedisStreamConsumer
from packages.contracts.common import TaskId
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.queue import QueueEnvelope, QueueMessageType


@pytest.mark.asyncio
async def test_dead_letter_queue_routes_inspects_replays_and_purges_entries() -> None:
    redis: Any = fakeredis.aioredis.FakeRedis()
    consumer = RedisStreamConsumer(redis, consumer_name="worker-1")
    dlq = DeadLetterQueue(redis)
    assert dlq.dlq_stream_key == DEFAULT_DLQ_STREAM_KEY

    await consumer.ensure_group()
    envelope = QueueEnvelope(
        message_type=QueueMessageType.task_run,
        task_id=TaskId("01ARZ3NDEKTSV4RRFFQ69G5FT9"),
        idempotency_key="task.run:dlq-test:1",
        attempt=3,
        trace_id="trace-dlq",
        payload={"mode": "deep"},
    )
    orig_id = await consumer.enqueue(envelope)
    read_items = await consumer.read(count=1, block_ms=10)
    assert len(read_items) == 1
    assert await consumer.pending_count() == 1

    # 1. Route failed message to DLQ and auto-acknowledge on source consumer group.
    dlq_id = await dlq.send_to_dlq(
        envelope,
        original_message_id=orig_id,
        reason="Exceeded maximum retry attempts",
        error_code="TOOL_TIMEOUT",
        attempts=3,
        consumer="worker-1",
        ack_group=consumer.group_name,
    )
    assert await consumer.pending_count() == 0
    assert await dlq.count() == 1

    # 2. Inspect DLQ entries via list_entries and get_entry.
    entries = await dlq.list_entries()
    assert len(entries) == 1
    entry = await dlq.get_entry(dlq_id)
    assert entry is not None
    assert entry.dlq_id == dlq_id
    assert entry.original_message_id == orig_id
    assert entry.reason == "Exceeded maximum retry attempts"
    assert entry.error_code == "TOOL_TIMEOUT"
    assert entry.attempts == 3
    assert entry.consumer == "worker-1"

    # 3. Replay DLQ entry back onto manus:tasks (increments attempt & removes from DLQ).
    replayed_stream_id = await dlq.replay(dlq_id, delete_from_dlq=True)
    assert replayed_stream_id != orig_id
    assert await dlq.count() == 0

    replayed_batch = await consumer.read(count=1, block_ms=10)
    assert len(replayed_batch) == 1
    assert replayed_batch[0].envelope.task_id == envelope.task_id
    assert replayed_batch[0].envelope.attempt == 4
    assert f":replay:{dlq_id}" in replayed_batch[0].envelope.idempotency_key
    assert await consumer.stream_length() == 2
    assert DEFAULT_STREAM_KEY == consumer.stream_key

    # 4. Replaying a non-existent DLQ ID raises NOT_FOUND_TASK; purge cleans up entries.
    with pytest.raises(AppError) as exc_info:
        await dlq.replay("9999999999999-0")
    assert exc_info.value.code == ErrorCode.NOT_FOUND_TASK

    dlq_id_2 = await dlq.send_to_dlq(
        envelope, original_message_id="1-0", reason="poison"
    )
    assert await dlq.purge(dlq_id_2) == 1
    assert await dlq.count() == 0
    await redis.aclose()
