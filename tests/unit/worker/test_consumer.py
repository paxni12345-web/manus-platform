"""Unit tests for apps.worker.consumer Streams consumption, dedup, DLQ, concurrency."""

from __future__ import annotations

import asyncio
from typing import Any

import fakeredis.aioredis

from apps.worker.consumer import TaskConsumer
from apps.worker.queue import DeadLetterQueue, IdempotencyStore, RedisStreamConsumer
from packages.contracts.common import TaskId
from packages.contracts.queue import QueueEnvelope, QueueMessageType


def _envelope(task_id: str, key: str) -> QueueEnvelope:
    return QueueEnvelope(
        message_type=QueueMessageType.task_run,
        task_id=TaskId(task_id),
        idempotency_key=key,
        trace_id=f"trc_{task_id}",
    )


async def test_consumer_deduplicates_duplicate_idempotency_keys() -> None:
    """Duplicate envelopes sharing an idempotency_key skip execution and are ACKed."""
    redis: Any = fakeredis.aioredis.FakeRedis()
    try:
        stream = RedisStreamConsumer(redis, stream_key="test:tasks:dedup")
        await stream.ensure_group()
        dlq = DeadLetterQueue(
            redis,
            dlq_stream_key="test:tasks:dedup:dlq",
            source_stream_key=stream.stream_key,
        )
        idemp = IdempotencyStore(redis)
        handled: list[str] = []

        async def handler(env: QueueEnvelope) -> None:
            handled.append(str(env.task_id))

        consumer = TaskConsumer(
            stream_consumer=stream,
            dlq=dlq,
            idempotency=idemp,
            handler=handler,
            block_ms=10,
        )
        await stream.enqueue(_envelope("tsk_d1", "dup-key-1"))
        await stream.enqueue(_envelope("tsk_d1", "dup-key-1"))

        res = await consumer.consume_once(reclaim_stale=False)
        assert handled == ["tsk_d1"]
        assert res.processed == 1
        assert res.deduplicated == 1
        assert res.acked == 2
        assert await stream.pending_count() == 0
    finally:
        await redis.aclose()


async def test_consumer_retries_then_sends_to_dlq() -> None:
    """Poison envelopes retry up to max_attempts then route to DeadLetterQueue."""
    redis: Any = fakeredis.aioredis.FakeRedis()
    try:
        stream = RedisStreamConsumer(redis, stream_key="test:tasks:dlq")
        await stream.ensure_group()
        dlq = DeadLetterQueue(
            redis,
            dlq_stream_key="test:tasks:dlq:out",
            source_stream_key=stream.stream_key,
        )
        idemp = IdempotencyStore(redis)
        attempts: list[int] = []

        async def failing_handler(env: QueueEnvelope) -> None:
            attempts.append(env.attempt)
            raise RuntimeError("boom")

        consumer = TaskConsumer(
            stream_consumer=stream,
            dlq=dlq,
            idempotency=idemp,
            handler=failing_handler,
            max_attempts=2,
            block_ms=10,
        )
        await stream.enqueue(_envelope("tsk_p1", "poison-key-1"))

        res = await consumer.run_until_idle(max_cycles=6, reclaim_stale=False)
        assert attempts == [1, 2]
        assert res.retried == 1
        assert res.dead_lettered == 1
        assert await dlq.count() == 1
        entries = await dlq.list_entries()
        assert entries[0].reason == "boom"
        assert entries[0].attempts == 2
    finally:
        await redis.aclose()


async def test_consumer_bounds_max_concurrency() -> None:
    """Semaphore enforces max_concurrency across concurrently dispatched entries."""
    redis: Any = fakeredis.aioredis.FakeRedis()
    try:
        stream = RedisStreamConsumer(redis, stream_key="test:tasks:conc")
        await stream.ensure_group()
        dlq = DeadLetterQueue(
            redis,
            dlq_stream_key="test:tasks:conc:dlq",
            source_stream_key=stream.stream_key,
        )
        idemp = IdempotencyStore(redis)
        active, peak, done = 0, 0, []

        async def slow_handler(env: QueueEnvelope) -> None:
            nonlocal active, peak
            active += 1
            peak = max(peak, active)
            await asyncio.sleep(0.03)
            active -= 1
            done.append(str(env.task_id))

        consumer = TaskConsumer(
            stream_consumer=stream,
            dlq=dlq,
            idempotency=idemp,
            handler=slow_handler,
            max_concurrency=2,
            block_ms=10,
        )
        for i in range(5):
            await stream.enqueue(_envelope(f"tsk_c{i}", f"conc-key-{i}"))

        res = await consumer.consume_once(count=10, reclaim_stale=False)
        assert res.processed == 5
        assert len(done) == 5
        assert peak <= 2
    finally:
        await redis.aclose()


async def test_consumer_serializes_same_task_id_within_batch() -> None:
    """Envelopes sharing a task_id execute sequentially even when concurrency > 1."""
    redis: Any = fakeredis.aioredis.FakeRedis()
    try:
        stream = RedisStreamConsumer(redis, stream_key="test:tasks:ser")
        await stream.ensure_group()
        dlq = DeadLetterQueue(
            redis,
            dlq_stream_key="test:tasks:ser:dlq",
            source_stream_key="test:tasks:ser",
        )
        idemp = IdempotencyStore(redis)
        active, peak = 0, 0

        async def handler(_env: QueueEnvelope) -> None:
            nonlocal active, peak
            active += 1
            peak = max(peak, active)
            await asyncio.sleep(0.02)
            active -= 1

        consumer = TaskConsumer(
            stream_consumer=stream,
            dlq=dlq,
            idempotency=idemp,
            handler=handler,
            max_concurrency=4,
            block_ms=10,
        )
        for i in range(3):
            await stream.enqueue(_envelope("tsk_same", f"ser-key-{i}"))

        res = await consumer.consume_once(count=10, reclaim_stale=False)
        assert res.processed == 3
        assert peak == 1
    finally:
        await redis.aclose()
