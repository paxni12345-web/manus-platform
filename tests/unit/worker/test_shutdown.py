"""Unit tests for apps.worker.shutdown graceful SIGTERM draining and requeue."""

from __future__ import annotations

import asyncio
import contextlib
import os
import signal
from datetime import UTC
from pathlib import Path
from typing import Any

import fakeredis.aioredis
import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import apps.worker.runner as _runner_mod
import packages.agent_core.checkpointer as _ckpt_mod
import packages.agent_core.event_emitter as _event_mod
from apps.worker.consumer import TaskConsumer
from apps.worker.queue import DeadLetterQueue, IdempotencyStore, RedisStreamConsumer
from apps.worker.runner import TaskRunner
from apps.worker.runtime_factory import RuntimeFactory
from apps.worker.shutdown import ShutdownCoordinator
from packages.agent_core.checkpointer import Checkpointer
from packages.config.settings import DatabaseSettings, LLMSettings, Settings
from packages.contracts.common import TaskId
from packages.contracts.llm import (
    LLMRequest,
    LLMResponse,
    StopReason,
    ToolUseBlock,
    Usage,
)
from packages.contracts.queue import QueueEnvelope, QueueMessageType
from packages.db.base import Base
from packages.db.models import TaskModel, UserModel
from packages.db.unit_of_work import UnitOfWork
from packages.llm.providers.mock import MockProvider
from packages.sandbox.providers import FakeProvider


def _patch_sqlite_utc(monkeypatch: pytest.MonkeyPatch) -> None:
    orig_row, orig_ckpt, orig_ev = (
        _runner_mod._row_to_task,
        _ckpt_mod._row_to_checkpoint,
        _event_mod._row_to_event,
    )

    def _fix(row: Any) -> Any:
        for attr in ("created_at", "ts"):
            val = getattr(row, attr, None)
            if val is not None and val.tzinfo is None:
                setattr(row, attr, val.replace(tzinfo=UTC))
        return row

    monkeypatch.setattr(_runner_mod, "_row_to_task", lambda r: orig_row(_fix(r)))
    monkeypatch.setattr(_ckpt_mod, "_row_to_checkpoint", lambda r: orig_ckpt(_fix(r)))
    monkeypatch.setattr(_event_mod, "_row_to_event", lambda r: orig_ev(_fix(r)))


async def test_sigterm_drains_current_step_checkpoints_and_requeues(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """SIGTERM stops pulling new work, checkpoints current step, and requeues resume."""
    _patch_sqlite_utc(monkeypatch)
    db_url = f"sqlite+aiosqlite:///{tmp_path / 'shut.db'}"
    engine = create_async_engine(db_url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sf = async_sessionmaker(engine, expire_on_commit=False)

    def uow_fn() -> UnitOfWork:
        return UnitOfWork(session_factory=sf)

    redis: Any = fakeredis.aioredis.FakeRedis()
    cfg = Settings(app_env="test", db=DatabaseSettings(url=db_url), llm=LLMSettings())
    shutdown: ShutdownCoordinator | None = None
    loop_task: asyncio.Task[None] | None = None
    try:
        async with uow_fn() as uow:
            uow.session.add(UserModel(id="usr_sh1", email="sh@example.com", name="SH"))
            uow.session.add(
                TaskModel(id="tsk_sh1", user_id="usr_sh1", title="S1", prompt="go")
            )
            uow.session.add(
                TaskModel(id="tsk_sh2", user_id="usr_sh1", title="S2", prompt="wait")
            )

        stream = RedisStreamConsumer(redis, stream_key="test:tasks:shut")
        await stream.ensure_group()
        dlq = DeadLetterQueue(
            redis,
            dlq_stream_key="test:tasks:shut:dlq",
            source_stream_key=stream.stream_key,
        )
        idemp = IdempotencyStore(redis)
        shutdown = ShutdownCoordinator(
            enqueue_fn=stream.enqueue,
            ack_fn=stream.ack,
            release_idempotency_fn=idemp.release,
        )
        shutdown.register_signals(signals=(signal.SIGTERM,))

        step_started = asyncio.Event()
        calls = 0

        class _SlowMockProvider(MockProvider):
            async def chat(self, request: LLMRequest) -> LLMResponse:
                nonlocal calls
                calls += 1
                step_started.set()
                await asyncio.sleep(0.06)
                return LLMResponse(
                    content=[
                        ToolUseBlock(
                            id=f"tu_{calls}", name="file_list", input={"path": "."}
                        )
                    ],
                    stop_reason=StopReason.tool_use,
                    usage=Usage(tokens_in=5, tokens_out=5),
                    model="mock",
                )

        factory = RuntimeFactory(
            settings=cfg,
            llm_provider=_SlowMockProvider(),
            sandbox_provider=FakeProvider(cfg),
            uow_factory=uow_fn,
            workspace_base_dir=tmp_path / "ws",
        )
        runner = TaskRunner(
            runtime_factory=factory, uow_factory=uow_fn, shutdown=shutdown
        )
        consumer = TaskConsumer(
            stream_consumer=stream,
            dlq=dlq,
            idempotency=idemp,
            handler=runner.handle,
            max_concurrency=1,
            batch_size=1,
            block_ms=10,
            stop_event=shutdown.stop_event,
            shutdown=shutdown,
        )
        await stream.enqueue(
            QueueEnvelope(
                message_type=QueueMessageType.task_run,
                task_id=TaskId("tsk_sh1"),
                idempotency_key="k1",
                trace_id="trc_sh1",
            )
        )
        await stream.enqueue(
            QueueEnvelope(
                message_type=QueueMessageType.task_run,
                task_id=TaskId("tsk_sh2"),
                idempotency_key="k2",
                trace_id="trc_sh2",
            )
        )

        loop_task = asyncio.create_task(consumer.run_forever())
        await asyncio.wait_for(step_started.wait(), timeout=3.0)
        os.kill(os.getpid(), signal.SIGTERM)
        await asyncio.sleep(0.02)
        assert shutdown.is_shutting_down is True
        assert shutdown.accepting_work is False

        report = await shutdown.shutdown(reason="sigterm", drain_timeout_seconds=5.0)
        await asyncio.wait_for(loop_task, timeout=3.0)
        assert "tsk_sh1" in report.requeued_task_ids

        ckpt = await Checkpointer(uow_factory=uow_fn).load_latest("tsk_sh1")
        assert ckpt is not None and ckpt.step_seq >= 1
        async with uow_fn() as uow:
            row1 = await uow.tasks.get("tsk_sh1")
            row2 = await uow.tasks.get("tsk_sh2")
            assert row1 is not None and row1.status == "running"
            assert row2 is not None and row2.status == "queued"

        next_entries = await stream.read(count=5, block_ms=10)
        msg_types = [
            (str(e.envelope.task_id), e.envelope.message_type) for e in next_entries
        ]
        assert ("tsk_sh1", QueueMessageType.task_resume) in msg_types
    finally:
        if loop_task is not None and not loop_task.done():
            loop_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await loop_task
        if shutdown is not None:
            shutdown.unregister_signals()
        await redis.aclose()
        await engine.dispose()
