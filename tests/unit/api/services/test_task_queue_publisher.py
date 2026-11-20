"""Unit tests for apps.api.services.task_queue_publisher Redis Streams enqueueing.

Verifies QueueEnvelope serialization onto manus:tasks, idempotency_key deduplication
preventing duplicate task execution, and dedup marker rollback when xadd fails.
"""

from __future__ import annotations

from typing import Any

import fakeredis.aioredis
import pytest

from apps.api.services.task_queue_publisher import (
    DEFAULT_STREAM_KEY,
    TaskQueuePublisher,
    encode_queue_fields,
)
from packages.contracts.common import TaskId
from packages.contracts.queue import QueueEnvelope, QueueMessageType


@pytest.mark.asyncio
async def test_task_queue_publisher_deduplicates_and_enqueues_once() -> None:
    redis: Any = fakeredis.aioredis.FakeRedis()
    publisher = TaskQueuePublisher(redis, maxlen=1000)
    task_id = TaskId("01ARZ3NDEKTSV4RRFFQ69G5FT1")

    # 1. First enqueue_task_run publishes to manus:tasks.
    first = await publisher.enqueue_task_run(
        task_id,
        idempotency_key="run-task-1",
        trace_id="trace-abc",
        payload={"mode": "fast"},
    )
    assert first.deduplicated is False
    assert first.stream_id is not None
    assert first.envelope.message_type == QueueMessageType.task_run

    # 2. Duplicate enqueue with same idempotency_key is skipped (no extra stream item).
    second = await publisher.enqueue_task_run(
        task_id,
        idempotency_key="run-task-1",
        trace_id="trace-abc",
    )
    assert second.deduplicated is True
    assert second.stream_id is None
    assert await redis.xlen(DEFAULT_STREAM_KEY) == 1

    # 3. Cancel and resume commands use distinct idempotency keys and enqueue cleanly.
    cancel_res = await publisher.enqueue_task_cancel(task_id, reason="user_stop")
    resume_res = await publisher.enqueue_task_resume(task_id, attempt=2)
    assert cancel_res.deduplicated is False
    assert resume_res.deduplicated is False
    assert await redis.xlen(DEFAULT_STREAM_KEY) == 3

    fields = encode_queue_fields(first.envelope)
    assert fields["task_id"] == str(task_id)
    assert fields["idempotency_key"] == "run-task-1"
    await redis.aclose()


@pytest.mark.asyncio
async def test_task_queue_publisher_rolls_back_dedup_key_when_xadd_fails() -> None:
    class _FailingXaddRedis:
        def __init__(self) -> None:
            self.keys: dict[str, str] = {}

        async def set(
            self,
            name: str,
            value: str,
            *,
            ex: int | None = None,
            nx: bool = False,
        ) -> Any:
            _ = ex
            if nx and name in self.keys:
                return False
            self.keys[name] = value
            return True

        async def delete(self, *names: str) -> int:
            removed = 0
            for name in names:
                if self.keys.pop(name, None) is not None:
                    removed += 1
            return removed

        async def xadd(self, name: str, fields: dict[str, str], **kwargs: Any) -> Any:
            _ = (name, fields, kwargs)
            raise RuntimeError("Redis stream write failure")

    stub_redis = _FailingXaddRedis()
    pub = TaskQueuePublisher(stub_redis)
    env = QueueEnvelope(
        message_type=QueueMessageType.task_run,
        task_id=TaskId("01ARZ3NDEKTSV4RRFFQ69G5FT2"),
        idempotency_key="retryable-key",
        trace_id="tr-1",
    )
    with pytest.raises(RuntimeError, match="write failure"):
        await pub.publish(env)

    # Dedup key was rolled back so a subsequent retry can claim it.
    assert stub_redis.keys == {}
