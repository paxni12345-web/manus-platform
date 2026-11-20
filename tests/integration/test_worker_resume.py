"""Integration tests for checkpoint-backed worker crash recovery and task resume.

Callers: Pytest B20 integration suite (`pytest tests/integration/`).
Constraints: Offline via SQLite + FakeRedis + MockProvider (< 250 LOC).
"""

from __future__ import annotations

from datetime import UTC, timedelta
from pathlib import Path
from typing import Any, cast

import fakeredis.aioredis as fakeredis_async
import pytest

import apps.worker.runner as _runner_mod
import packages.agent_core.checkpointer as _ckpt_mod
import packages.agent_core.event_emitter as _event_mod
from apps.worker.consumer import TaskConsumer
from apps.worker.queue.dead_letter import DeadLetterQueue
from apps.worker.queue.idempotency_store import IdempotencyStore
from apps.worker.queue.redis_streams import RedisStreamConsumer
from apps.worker.recovery import StaleTaskRecovery
from apps.worker.runner import TaskRunner
from apps.worker.runtime_factory import RuntimeFactory
from apps.worker.task_lock import TaskLockManager
from packages.agent_core.checkpointer import Checkpointer
from packages.config.settings import Settings
from packages.contracts.checkpoint import AgentStateSnapshot
from packages.contracts.common import TaskId, utc_now
from packages.contracts.llm import LLMMessage, LLMRole, TextBlock
from packages.contracts.message import Role
from packages.contracts.queue import QueueEnvelope, QueueMessageType
from packages.contracts.task import TaskStatus
from packages.db.base import Base
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.unit_of_work import UnitOfWork
from packages.llm.providers.mock import MockProvider
from tests.fixtures.factories import make_task_model, make_user_model, persist_model


def _uow_factory(factory: Any) -> Any:
    return lambda: UnitOfWork(session_factory=factory, autocommit=True)


class _NoEvalRedis:
    """FakeRedis adapter omitting Lua eval so TaskLockManager uses GET/DEL."""

    eval = None

    def __init__(self, inner: Any) -> None:
        self._inner = inner

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)


def _patch_sqlite_utc(monkeypatch: pytest.MonkeyPatch) -> None:
    orig_row = _runner_mod._row_to_task
    orig_ckpt = _ckpt_mod._row_to_checkpoint
    orig_ev = _event_mod._row_to_event

    def _fix_ca(row: Any) -> Any:
        for attr in ("created_at", "ts"):
            ca = getattr(row, attr, None)
            if ca is not None and ca.tzinfo is None:
                setattr(row, attr, ca.replace(tzinfo=UTC))
        return row

    monkeypatch.setattr(_runner_mod, "_row_to_task", lambda r: orig_row(_fix_ca(r)))
    monkeypatch.setattr(
        _ckpt_mod, "_row_to_checkpoint", lambda r: orig_ckpt(_fix_ca(r))
    )
    monkeypatch.setattr(_event_mod, "_row_to_event", lambda r: orig_ev(_fix_ca(r)))


@pytest.mark.asyncio
async def test_worker_resume_recovers_from_checkpoint_without_duplicate_messages(
    tmp_path: Path,
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _patch_sqlite_utc(monkeypatch)
    db_file = tmp_path / "worker_resume.db"
    engine = create_db_engine(f"sqlite+aiosqlite:///{db_file}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = create_session_factory(engine)
    redis = fakeredis_async.FakeRedis(decode_responses=True)
    uow_factory = _uow_factory(session_factory)

    try:
        stale_now = utc_now()
        async with uow_factory() as uow:
            user = make_user_model(
                id="01ARZ3NDEKTSV4RRFFQ69G5FB1",
                email="resume@example.com",
                plan_id="pro",
            )
            await persist_model(uow.session, user)
            task = make_task_model(
                id="01ARZ3NDEKTSV4RRFFQ69G5FB2",
                user_id=user.id,
                title="Interrupted run",
                prompt="Resume quarterly audit",
                status="running",
            )
            task.last_heartbeat_at = stale_now - timedelta(seconds=120)
            await persist_model(uow.session, task)
            await uow.messages.append(
                task_id=task.id,
                role=Role.user,
                content=task.prompt,
            )
            task_id = task.id

        # Worker-1 saved a checkpoint at step_seq=2 right before dying.
        ckpt = Checkpointer(uow_factory=uow_factory)
        snap = AgentStateSnapshot(
            task_id=TaskId(task_id),
            status=TaskStatus.running,
            messages=[
                LLMMessage(
                    role=LLMRole.user,
                    content=[TextBlock(text="Resume quarterly audit")],
                ),
                LLMMessage(
                    role=LLMRole.assistant,
                    content=[TextBlock(text="Completed step 1 and step 2.")],
                ),
                LLMMessage(
                    role=LLMRole.user,
                    content=[TextBlock(text="Continue to final summary.")],
                ),
            ],
            step_seq=2,
        )
        await ckpt.save(snap)

        # Simulate stale-stream message still pending from dead worker-1.
        dead_stream = RedisStreamConsumer(cast(Any, redis), consumer_name="wk-dead")
        await dead_stream.ensure_group()
        await dead_stream.enqueue(
            QueueEnvelope(
                message_type=QueueMessageType.task_run,
                task_id=TaskId(task_id),
                idempotency_key=f"task.run:{task_id}",
                trace_id="trace-dead-1",
            )
        )
        delivered = await dead_stream.read(count=1, block_ms=10)
        assert len(delivered) == 1

        # Recovery sweeper detects expired heartbeat and enqueues task.resume.
        recovery = StaleTaskRecovery(
            uow_factory=uow_factory,
            redis_client=redis,
            task_lock=TaskLockManager(cast(Any, _NoEvalRedis(redis))),
            stale_after_seconds=30.0,
            clock=lambda: stale_now,
        )
        rep = await recovery.recover_once()
        assert rep.recovered_task_ids == [task_id]
        assert rep.checkpoint_seqs[task_id] == 2

        # Survivor worker-2 reclaims pending entry + consumes task.resume cleanly.
        survivor_stream = RedisStreamConsumer(cast(Any, redis), consumer_name="wk-2")
        runner = TaskRunner(
            runtime_factory=RuntimeFactory(
                settings=test_settings,
                llm_provider=MockProvider(["Final resumed audit report."]),
                redis_client=redis,
                uow_factory=uow_factory,
                workspace_base_dir=tmp_path / "ws_resume",
            ),
            uow_factory=uow_factory,
            task_lock=TaskLockManager(cast(Any, _NoEvalRedis(redis))),
            redis_client=redis,
            worker_id="wk-2",
        )
        consumer = TaskConsumer(
            stream_consumer=survivor_stream,
            dlq=DeadLetterQueue(cast(Any, redis)),
            idempotency=IdempotencyStore(cast(Any, redis)),
            handler=runner.handle,
            max_concurrency=1,
            batch_size=1,
            claim_idle_ms=0,
            block_ms=10,
        )
        res = await consumer.run_until_idle(max_cycles=5, reclaim_stale=True)
        assert res.errors == []
        assert res.processed >= 1

        async with uow_factory() as uow:
            final_task = await uow.tasks.get(task_id)
            assert final_task is not None
            assert final_task.status == TaskStatus.done.value
            msgs = await uow.messages.list_for_task(task_id)
            user_msgs = [m for m in msgs if m.role == Role.user.value]
            assert len(user_msgs) == 1
            events = await uow.events.list_since(task_id, since_seq=0)
            assert any(e.type == "task_done" for e in events)
    finally:
        await redis.aclose()
        await close_engine(engine)
