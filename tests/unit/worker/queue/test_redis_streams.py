"""Unit tests for apps.worker.queue.redis_streams consumer group and stale claim.

Verifies XREADGROUP consumption, XACK acknowledgement, envelope field encoding and
decoding, and XAUTOCLAIM recovery of idle messages from a dead consumer.
"""

from __future__ import annotations

from typing import Any

import fakeredis.aioredis
import pytest

from apps.worker.queue.redis_streams import (
    RedisStreamConsumer,
    decode_envelope_fields,
    encode_envelope_fields,
)
from packages.contracts.common import TaskId
from packages.contracts.queue import QueueEnvelope, QueueMessageType


def _sample_envelope(task_suffix: str = "1") -> QueueEnvelope:
    return QueueEnvelope(
        message_type=QueueMessageType.task_run,
        task_id=TaskId(f"01ARZ3NDEKTSV4RRFFQ69G5FT{task_suffix}"),
        idempotency_key=f"task.run:{task_suffix}",
        attempt=1,
        trace_id=f"trace-{task_suffix}",
        payload={"prompt": "run test"},
    )


@pytest.mark.asyncio
async def test_redis_stream_consumer_reads_acks_and_reclaims_stale_messages() -> None:
    redis: Any = fakeredis.aioredis.FakeRedis()
    dead_worker = RedisStreamConsumer(redis, consumer_name="worker-dead")
    live_worker = RedisStreamConsumer(redis, consumer_name="worker-live")

    assert await dead_worker.ensure_group() is True
    assert await dead_worker.ensure_group() is False  # Idempotent BUSYGROUP

    env1 = _sample_envelope("1")
    env2 = _sample_envelope("2")
    msg1_id = await dead_worker.enqueue(env1)
    msg2_id = await dead_worker.enqueue(env2)
    assert await dead_worker.stream_length() == 2

    # 1. Dead worker reads 1 message and crashes before XACK.
    entries_dead = await dead_worker.read(count=1, block_ms=10)
    assert len(entries_dead) == 1
    assert entries_dead[0].message_id == msg1_id
    assert entries_dead[0].envelope.task_id == env1.task_id
    assert await dead_worker.pending_count() == 1

    # 2. Live worker reads the next undelivered message (msg2) and acknowledges it.
    entries_live = await live_worker.read(count=10, block_ms=10)
    assert [e.message_id for e in entries_live] == [msg2_id]
    assert await live_worker.ack(msg2_id) == 1
    assert await live_worker.pending_count() == 1

    # 3. Live worker reclaims msg1 from dead_worker via XAUTOCLAIM (min_idle_ms=0).
    _next_cursor, reclaimed = await live_worker.claim_stale(min_idle_ms=0, count=10)
    assert len(reclaimed) == 1
    assert reclaimed[0].message_id == msg1_id
    assert reclaimed[0].envelope.idempotency_key == env1.idempotency_key

    # 4. Live worker acknowledges the reclaimed message -> 0 pending.
    assert await live_worker.ack(msg1_id) == 1
    assert await live_worker.pending_count() == 0

    # Roundtrip field encode/decode (including flat fields without "envelope" key).
    encoded = encode_envelope_fields(env1)
    assert decode_envelope_fields(encoded).task_id == env1.task_id
    flat_fields = {k: v for k, v in encoded.items() if k != "envelope"}
    flat_fields["payload"] = '{"prompt":"run test"}'
    assert decode_envelope_fields(flat_fields).payload == {"prompt": "run test"}
    await redis.aclose()
