"""Unit tests for apps.worker.runner completion, failure, and cancellation."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import UTC
from pathlib import Path
from typing import Any

import fakeredis.aioredis
import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import apps.worker.runner as _runner_mod
import packages.agent_core.checkpointer as _ckpt_mod
import packages.agent_core.event_emitter as _event_mod
from apps.worker.runner import TaskRunner
from apps.worker.runtime_factory import RuntimeFactory
from apps.worker.task_lock import TaskLockManager
from packages.config.settings import DatabaseSettings, LLMSettings, Settings
from packages.contracts.common import TaskId
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.llm import (
    LLMRequest,
    LLMResponse,
    StopReason,
    TextBlock,
    ToolUseBlock,
    Usage,
)
from packages.contracts.queue import QueueEnvelope, QueueMessageType
from packages.contracts.task import TaskStatus
from packages.db.base import Base
from packages.db.models import TaskModel, UserModel
from packages.db.unit_of_work import UnitOfWork
from packages.llm.providers.mock import MockMatcher, MockProvider
from packages.sandbox.providers import FakeProvider


class _NoLuaRedis:
    def __init__(self, inner: Any) -> None:
        self._inner = inner

    async def set(self, name: str, value: str, **kw: Any) -> Any:
        return await self._inner.set(name, value, **kw)

    async def get(self, name: str) -> Any:
        return await self._inner.get(name)

    async def incr(self, name: str) -> int:
        return int(await self._inner.incr(name))

    async def delete(self, *names: str) -> int:
        return int(await self._inner.delete(*names))

    async def pexpire(self, name: str, time: int) -> Any:
        return await self._inner.pexpire(name, time)


def _cfg(db_url: str) -> Settings:
    return Settings(app_env="test", db=DatabaseSettings(url=db_url), llm=LLMSettings())


async def _setup_db(db_path: Path) -> tuple[Any, Callable[[], UnitOfWork], Settings]:
    url = f"sqlite+aiosqlite:///{db_path}"
    engine = create_async_engine(url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sf = async_sessionmaker(engine, expire_on_commit=False)
    async with UnitOfWork(session_factory=sf) as uow:
        uow.session.add(UserModel(id="usr_run1", email="r@example.com", name="Runner"))

    def uow_fn() -> UnitOfWork:
        return UnitOfWork(session_factory=sf)

    return engine, uow_fn, _cfg(url)


def _env(tid: str, kind: QueueMessageType, key: str, **payload: Any) -> QueueEnvelope:
    return QueueEnvelope(
        message_type=kind,
        task_id=TaskId(tid),
        idempotency_key=key,
        trace_id=f"trc_{tid}",
        payload=payload,
    )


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


async def test_runner_completes_task_and_skips_terminal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Runner executes queued task to done, updates DB, and skips repeat runs."""
    _patch_sqlite_utc(monkeypatch)
    engine, uow_fn, cfg = await _setup_db(tmp_path / "run_ok.db")
    redis: Any = fakeredis.aioredis.FakeRedis()
    try:
        async with uow_fn() as uow:
            uow.session.add(
                TaskModel(id="tsk_ok1", user_id="usr_run1", title="T", prompt="say hi")
            )
        llm = MockProvider(
            matchers=[MockMatcher(lambda _r: True, "All finished.", max_uses=5)]
        )
        factory = RuntimeFactory(
            settings=cfg,
            llm_provider=llm,
            sandbox_provider=FakeProvider(cfg),
            redis_client=redis,
            uow_factory=uow_fn,
            workspace_base_dir=tmp_path / "ws",
        )
        runner = TaskRunner(
            runtime_factory=factory,
            uow_factory=uow_fn,
            task_lock=TaskLockManager(_NoLuaRedis(redis)),
            redis_client=redis,
        )
        out = await runner.handle(_env("tsk_ok1", QueueMessageType.task_run, "k-ok-1"))
        assert out.status == TaskStatus.done
        assert out.skipped is False
        async with uow_fn() as uow:
            row = await uow.tasks.get("tsk_ok1")
            assert row is not None and row.status == "done"

        repeat = await runner.handle(
            _env("tsk_ok1", QueueMessageType.task_run, "k-ok-2")
        )
        assert repeat.skipped is True and repeat.reason == "already_terminal"
    finally:
        await redis.aclose()
        await engine.dispose()


async def test_runner_marks_task_failed_on_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Unhandled LLM/runtime errors transition task to failed and record task.failed."""
    _patch_sqlite_utc(monkeypatch)
    engine, uow_fn, cfg = await _setup_db(tmp_path / "run_err.db")
    try:
        async with uow_fn() as uow:
            row = TaskModel(id="tsk_err1", user_id="usr_run1", title="E", prompt="fail")
            uow.session.add(row)
        llm = MockProvider([RuntimeError("model crashed")] * 2)
        factory = RuntimeFactory(
            settings=cfg,
            llm_provider=llm,
            sandbox_provider=FakeProvider(cfg),
            uow_factory=uow_fn,
        )
        runner = TaskRunner(runtime_factory=factory, uow_factory=uow_fn)
        out = await runner.handle(
            _env("tsk_err1", QueueMessageType.task_run, "k-err-1")
        )
        assert out.status == TaskStatus.failed
        assert "model crashed" in out.summary
        async with uow_fn() as uow:
            got = await uow.tasks.get("tsk_err1")
            assert got is not None and got.status == "failed"
    finally:
        await engine.dispose()


async def test_runner_cancels_active_task_and_handles_missing_task(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """task.cancel cancels an active run cooperatively; unknown tasks fail fast."""
    _patch_sqlite_utc(monkeypatch)
    engine, uow_fn, cfg = await _setup_db(tmp_path / "run_cancel.db")
    try:
        async with uow_fn() as uow:
            row = TaskModel(id="tsk_can1", user_id="usr_run1", title="C", prompt="loop")
            uow.session.add(row)

        calls = 0

        def slow_step(_req: LLMRequest) -> LLMResponse:
            nonlocal calls
            calls += 1
            u = Usage(tokens_in=5, tokens_out=5)
            if calls == 1:
                plan = (
                    '{"goal":"C","items":[{"id":"1","title":"W","status":"pending"}]}'
                )
                return LLMResponse(
                    content=[TextBlock(text=plan)],
                    stop_reason=StopReason.end_turn,
                    usage=u,
                    model="mock",
                )
            tu = ToolUseBlock(id=f"tu_{calls}", name="file_list", input={"path": "."})
            return LLMResponse(
                content=[tu], stop_reason=StopReason.tool_use, usage=u, model="mock"
            )

        llm = MockProvider(matchers=[MockMatcher(lambda _r: True, slow_step)])
        factory = RuntimeFactory(
            settings=cfg,
            llm_provider=llm,
            sandbox_provider=FakeProvider(cfg),
            uow_factory=uow_fn,
            workspace_base_dir=tmp_path / "ws",
        )
        runner = TaskRunner(runtime_factory=factory, uow_factory=uow_fn)

        async def _slow_handle() -> Any:
            return await runner.handle(
                _env("tsk_can1", QueueMessageType.task_run, "k-c1")
            )

        task = asyncio.create_task(_slow_handle())
        for _ in range(40):
            if runner.get_active_cancel_token("tsk_can1") is not None:
                break
            await asyncio.sleep(0.01)

        c_env = _env(
            "tsk_can1", QueueMessageType.task_cancel, "k-c2", reason="stop_now"
        )
        cancel_out = await runner.handle(c_env)
        assert cancel_out.status == TaskStatus.cancelled
        run_out = await asyncio.wait_for(task, timeout=5.0)
        assert run_out.status == TaskStatus.cancelled

        with pytest.raises(AppError) as exc_info:
            await runner.handle(_env("tsk_missing", QueueMessageType.task_run, "k-m"))
        assert exc_info.value.code == ErrorCode.NOT_FOUND_TASK
    finally:
        await engine.dispose()


async def test_runner_reports_cancelled_when_late_error_follows_cancel(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An error raised after task.cancel must not be reported as a failure."""
    _patch_sqlite_utc(monkeypatch)
    engine, uow_fn, cfg = await _setup_db(tmp_path / "run_race.db")
    try:
        async with uow_fn() as uow:
            row = TaskModel(id="tsk_race", user_id="usr_run1", title="R", prompt="p")
            uow.session.add(row)

        factory = RuntimeFactory(
            settings=cfg,
            llm_provider=MockProvider(),
            sandbox_provider=FakeProvider(cfg),
            uow_factory=uow_fn,
            workspace_base_dir=tmp_path / "ws",
        )
        runner = TaskRunner(runtime_factory=factory, uow_factory=uow_fn)

        async def _cancel_then_raise(*args: Any) -> Any:
            await args[-1].cancel("stop_now")
            raise RuntimeError("late write collided with cancel")

        monkeypatch.setattr(runner, "_run_or_resume", _cancel_then_raise)
        out = await runner.handle(_env("tsk_race", QueueMessageType.task_run, "k-r"))
        assert out.status == TaskStatus.cancelled
        assert out.reason == "stop_now"
    finally:
        await engine.dispose()
