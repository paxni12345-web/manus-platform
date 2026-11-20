"""Chaos tests for abrupt mid-task worker death and stale task crash recovery.

Callers: Pytest chaos suite (`pytest -m chaos tests/chaos`).
Constraints: Offline via SQLite + FakeRedis; verifies heartbeat recovery and XAUTOCLAIM.
"""

from __future__ import annotations

import asyncio
from datetime import timedelta
from pathlib import Path
from typing import Any, cast

import fakeredis.aioredis as fakeredis_async
import pytest

from apps.worker.heartbeat import TaskHeartbeat
from apps.worker.queue.redis_streams import RedisStreamConsumer
from apps.worker.recovery import StaleTaskRecovery
from apps.worker.task_lock import TaskLockManager
from packages.contracts.common import TaskId, utc_now
from packages.contracts.queue import QueueEnvelope, QueueMessageType
from packages.contracts.task import TaskStatus
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.repositories.task_repo import TaskRepository
from packages.db.repositories.user_repo import UserRepository
from packages.db.unit_of_work import UnitOfWork


def _uow_factory(factory: Any) -> Any:
    return lambda: UnitOfWork(session_factory=factory, autocommit=True)


@pytest.mark.chaos
@pytest.mark.asyncio
async def test_kill_worker_triggers_heartbeat_expiry_and_checkpoint_resume(
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "kill_worker.db"
    engine = create_db_engine(f"sqlite+aiosqlite:///{db_path}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)
    redis = fakeredis_async.FakeRedis()

    try:
        t0 = utc_now()
        async with UnitOfWork(factory) as uow:
            user = await UserRepository(uow.session).upsert_from_oauth(
                provider="google",
                subject="chaos-wk",
                email="chaos-wk@example.com",
                name="Chaos Worker",
            )
            task = await TaskRepository(uow.session).create(
                user_id=user.id,
                title="Long analysis",
                prompt="Analyze quarterly numbers",
            )
            await uow.tasks.transition(task.id, TaskStatus.queued, TaskStatus.running)
            await uow.tasks.touch_heartbeat(task.id, now=t0 - timedelta(seconds=60))
            await uow.checkpoints.save(
                task_id=task.id,
                step_seq=7,
                state={"step": 7, "cursor": "page_7"},
            )
            task_id = task.id

        lock_mgr = TaskLockManager(cast(Any, redis), lease_ttl_seconds=0.05)
        lease = await lock_mgr.acquire(
            task_id, worker_id="worker-dead", ttl_seconds=0.05
        )
        assert lease is not None

        # Simulate abrupt kill -9: heartbeat stops without releasing the Redis lease.
        hb = TaskHeartbeat(
            task_id,
            interval_seconds=0.02,
            uow_factory=_uow_factory(factory),
        )
        hb.start()
        await hb.stop()

        recovery = StaleTaskRecovery(
            uow_factory=_uow_factory(factory),
            redis_client=redis,
            task_lock=lock_mgr,
            stale_after_seconds=30.0,
            clock=lambda: t0,
        )
        blocked = await recovery.recover_once()
        assert blocked.skipped_locked_ids == [task_id]
        assert blocked.recovered_task_ids == []

        await asyncio.sleep(0.08)
        recovered = await recovery.recover_once()
        assert recovered.recovered_task_ids == [task_id]
        assert recovered.checkpoint_seqs[task_id] == 7

        # Repeat sweep is deduplicated so recovery never dispatches duplicate runs.
        deduped = await recovery.recover_once()
        assert deduped.skipped_dedup_ids == [task_id]
        assert deduped.recovered_task_ids == []

        consumer = RedisStreamConsumer(
            cast(Any, redis), consumer_name="worker-survivor"
        )
        await consumer.ensure_group()
        entries = await consumer.read(count=5, block_ms=10)
        assert len(entries) == 1
        assert entries[0].envelope.message_type == QueueMessageType.task_resume
        assert entries[0].envelope.payload["checkpoint_seq"] == 7
        assert await consumer.ack(entries[0].message_id) == 1
    finally:
        await redis.aclose()
        await close_engine(engine)


@pytest.mark.chaos
@pytest.mark.asyncio
async def test_kill_worker_mid_stream_reclaims_pending_entry() -> None:
    redis = fakeredis_async.FakeRedis()
    try:
        dead_consumer = RedisStreamConsumer(
            cast(Any, redis), consumer_name="worker-dead"
        )
        survivor = RedisStreamConsumer(cast(Any, redis), consumer_name="worker-2")
        await dead_consumer.ensure_group()

        envelope = QueueEnvelope(
            message_type=QueueMessageType.task_run,
            task_id=TaskId("01ARZ3NDEKTSV4RRFFQ69G5FBW"),
            idempotency_key="task.run:chaos-1",
            trace_id="trace-chaos-1",
        )
        await dead_consumer.enqueue(envelope)

        delivered = await dead_consumer.read(count=1, block_ms=10)
        assert len(delivered) == 1
        assert await dead_consumer.pending_count() == 1

        # Dead consumer never ACKs; survivor reclaims idle PEL message cleanly.
        _next_id, reclaimed = await survivor.claim_stale(min_idle_ms=0, count=5)
        assert len(reclaimed) == 1
        assert reclaimed[0].envelope.task_id == envelope.task_id
        assert reclaimed[0].envelope.idempotency_key == envelope.idempotency_key
        assert await survivor.ack(reclaimed[0].message_id) == 1
        assert await survivor.pending_count() == 0
    finally:
        await redis.aclose()
