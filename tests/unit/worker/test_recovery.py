"""Unit tests for apps.worker.recovery stale heartbeat detection and resume enqueue."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import fakeredis.aioredis
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from apps.worker.queue.redis_streams import RedisStreamConsumer
from apps.worker.recovery import StaleTaskRecovery
from apps.worker.task_lock import TaskLockManager
from packages.agent_core.checkpointer import Checkpointer
from packages.agent_core.state import AgentRuntimeState
from packages.contracts.common import TaskId, UserId
from packages.contracts.queue import QueueMessageType
from packages.contracts.task import Task, TaskMode, TaskStatus
from packages.db.base import Base
from packages.db.models import TaskModel, UserModel
from packages.db.unit_of_work import UnitOfWork


class _NoLuaRedis:
    def __init__(self, inner: Any) -> None:
        self._inner = inner

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)


async def test_recovery_enqueues_resume_for_stale_unlocked_tasks(
    tmp_path: Path,
) -> None:
    """Stale unlocked tasks emit task.resume with checkpoint_seq without duplicates."""
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'rec.db'}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sf = async_sessionmaker(engine, expire_on_commit=False)

    def uow_fn() -> UnitOfWork:
        return UnitOfWork(session_factory=sf)

    now = datetime.now(UTC)
    stale_at = now - timedelta(seconds=90)
    redis: Any = fakeredis.aioredis.FakeRedis()
    try:
        async with uow_fn() as uow:
            uow.session.add(
                UserModel(id="usr_rec1", email="rec@example.com", name="Rec")
            )
            uow.session.add(
                TaskModel(
                    id="tsk_stale",
                    user_id="usr_rec1",
                    title="Stale",
                    prompt="work",
                    status="running",
                    last_heartbeat_at=stale_at,
                )
            )
            uow.session.add(
                TaskModel(
                    id="tsk_locked",
                    user_id="usr_rec1",
                    title="Locked",
                    prompt="work",
                    status="running",
                    last_heartbeat_at=stale_at,
                )
            )
            uow.session.add(
                TaskModel(
                    id="tsk_fresh",
                    user_id="usr_rec1",
                    title="Fresh",
                    prompt="work",
                    status="running",
                    last_heartbeat_at=now - timedelta(seconds=3),
                )
            )

        state = AgentRuntimeState.from_task(
            Task(
                id=TaskId("tsk_stale"),
                user_id=UserId("usr_rec1"),
                title="Stale",
                prompt="work",
                mode=TaskMode.fast,
                status=TaskStatus.running,
                created_at=now,
            )
        ).model_copy(update={"step_seq": 4})
        await Checkpointer(uow_factory=uow_fn).save(state)

        lock_mgr = TaskLockManager(_NoLuaRedis(redis))
        await lock_mgr.acquire("tsk_locked", worker_id="worker-live")

        stream = RedisStreamConsumer(redis, stream_key="manus:tasks:rec")
        await stream.ensure_group()
        recovery = StaleTaskRecovery(
            uow_factory=uow_fn,
            redis_client=redis,
            stream_key="manus:tasks:rec",
            task_lock=lock_mgr,
            stale_after_seconds=30.0,
            clock=lambda: now,
        )

        first = await recovery.recover_once()
        assert first.scanned == 2
        assert first.recovered_task_ids == ["tsk_stale"]
        assert first.skipped_locked_ids == ["tsk_locked"]
        assert first.checkpoint_seqs == {"tsk_stale": 4}

        entries = await stream.read(count=5, block_ms=10)
        assert len(entries) == 1
        assert entries[0].envelope.message_type == QueueMessageType.task_resume
        assert entries[0].envelope.payload["checkpoint_seq"] == 4

        second = await recovery.recover_once()
        assert second.recovered_task_ids == []
        assert second.skipped_dedup_ids == ["tsk_stale"]
        assert second.skipped_locked_ids == ["tsk_locked"]
    finally:
        await redis.aclose()
        await engine.dispose()
