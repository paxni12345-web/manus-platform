"""Task execution runner connecting queue envelopes, locks, heartbeats, AgentRuntime.

Callers: apps.worker.consumer, apps.worker.main, worker runner tests.
Constraints: Acquires distributed lock, runs heartbeat, syncs final DB state & bus.
"""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC
from decimal import Decimal
from typing import Any

import apps.worker.heartbeat as _hb
import apps.worker.shutdown as _sd
import packages.agent_core as _ac
import packages.contracts.common as _cc
import packages.contracts.errors as _ce
import packages.contracts.events.base as _evb
import packages.contracts.events.lifecycle as _evl
import packages.contracts.queue as _q
import packages.contracts.task as _tk
from apps.worker.event_bus import WorkerEventBus
from apps.worker.metrics import WorkerMetrics
from apps.worker.runtime_factory import RuntimeFactory
from apps.worker.task_lock import TaskLockManager
from packages.observability import set_task_id, set_trace_id

UowFactory = Callable[[], Any]


@dataclass(frozen=True, slots=True)
class TaskRunOutcome:
    """Structured outcome returned by ``TaskRunner.handle``."""

    task_id: str
    message_type: _q.QueueMessageType
    status: _tk.TaskStatus | None
    skipped: bool = False
    reason: str | None = None
    summary: str = ""
    steps_executed: int = 0
    spent_usd: Decimal = Decimal("0")


class _UowTaskRepo:
    def __init__(self, uow_factory: UowFactory) -> None:
        self._uow = uow_factory

    async def get(self, entity_id: str) -> Any | None:
        async with self._uow() as uow:
            return await uow.tasks.get(entity_id)

    async def transition(self, *args: Any, **kw: Any) -> Any | None:
        async with self._uow() as uow:
            return await uow.tasks.transition(*args, **kw)


def _row_to_task(row: Any) -> _tk.Task:
    g = getattr
    budget = _tk.TaskBudget(
        max_usd=Decimal(str(g(row, "budget_usd", "1.00"))),
        max_steps=int(g(row, "budget_max_steps", 80)),
        max_seconds=int(g(row, "budget_max_seconds", 1800)),
    )
    ca = g(row, "created_at", None) or _cc.utc_now()
    if ca.tzinfo is None:
        ca = ca.replace(tzinfo=UTC)
    return _tk.Task(
        id=_cc.TaskId(str(row.id)),
        user_id=_cc.UserId(str(row.user_id)),
        title=str(g(row, "title", "Task")),
        prompt=str(row.prompt),
        mode=_tk.TaskMode(str(g(row, "mode", "fast"))),
        status=_tk.TaskStatus(str(row.status)),
        budget=budget,
        spent_usd=Decimal(str(g(row, "spent_usd", "0"))),
        created_at=ca,
    )


class TaskRunner:
    """Executes ``task.run``, ``task.resume``, and ``task.cancel`` queue envelopes."""

    def __init__(
        self,
        *,
        runtime_factory: RuntimeFactory | None = None,
        uow_factory: UowFactory | None = None,
        task_lock: TaskLockManager | None = None,
        event_bus: WorkerEventBus | None = None,
        redis_client: Any = None,
        metrics: WorkerMetrics | None = None,
        heartbeat_interval_seconds: float = _hb.DEFAULT_HEARTBEAT_INTERVAL_SECONDS,
        worker_id: str = "worker-1",
        shutdown: _sd.ShutdownCoordinator | None = None,
    ) -> None:
        self._uow, self._redis = uow_factory, redis_client
        rf_cls = RuntimeFactory
        self._factory = runtime_factory or rf_cls(
            redis_client=redis_client, uow_factory=uow_factory
        )
        self._lock, self._shutdown = task_lock, shutdown
        bus = WorkerEventBus(redis_client) if redis_client else None
        self._event_bus = event_bus or bus
        self._metrics = metrics or WorkerMetrics(worker_id=worker_id)
        self._hb_s, self._worker_id = heartbeat_interval_seconds, worker_id
        self._active_tokens: dict[str, _ac.CancelToken] = {}

    def get_active_cancel_token(self, task_id: str) -> _ac.CancelToken | None:
        """Return active CancelToken for a currently running task, if any."""
        return self._active_tokens.get(str(task_id))

    async def _sync_db_status(
        self, tid: str, target: _tk.TaskStatus, **kw: Any
    ) -> None:
        if self._uow is None:
            return
        spent_usd: Decimal | None = kw.get("spent_usd")
        ev: tuple[_evb.EventType, dict[str, Any]] | None = kw.get("ev")
        async with self._uow() as uow:
            if (row := await uow.tasks.get(tid)) is None:
                return
            cur = _tk.TaskStatus(str(row.status))
            if cur != target and cur not in _tk.TERMINAL_TASK_STATUSES:
                await uow.tasks.transition(tid, cur, target)
            prev = Decimal(str(getattr(row, "spent_usd", 0) or 0))
            if spent_usd is not None and spent_usd > prev:
                await uow.tasks.add_spend(tid, spent_usd - prev)
            if ev is not None:
                await uow.events.append(task_id=tid, event_type=ev[0], payload=ev[1])

    async def _handle_cancel(self, env: _q.QueueEnvelope) -> TaskRunOutcome:
        tid = str(env.task_id)
        reason = str(env.payload.get("reason") or "user_requested")
        if (tok := self._active_tokens.get(tid)) is not None:
            await tok.cancel(reason)
        if self._event_bus is not None:
            with contextlib.suppress(Exception):
                await self._event_bus.publish_cancel(tid, reason=reason)
        pl = _evl.TaskCancelled(reason=reason).model_dump(mode="json")
        st = _tk.TaskStatus.cancelled
        await self._sync_db_status(tid, st, ev=(_evb.EventType.task_cancelled, pl))
        return TaskRunOutcome(tid, env.message_type, st, reason=reason)

    async def _run_or_resume(
        self, rt: _ac.AgentRuntime, env: _q.QueueEnvelope, task: _tk.Task, tok: Any
    ) -> _ac.LoopResult:
        tid = str(task.id)
        is_res = env.message_type == _q.QueueMessageType.task_resume
        if is_res or task.status == _tk.TaskStatus.running:
            ckpt = rt.checkpointer or _ac.Checkpointer(uow_factory=self._uow)
            if await ckpt.load_latest(tid) is not None:
                rep = env.payload.get("user_reply")
                txt = None if rep is None else str(rep)
                return await rt.resume_task(tid, user_reply=txt, cancel_token=tok)
        return await rt.run_task(task, cancel_token=tok)

    def _build_bundle(self, tid: str, task: _tk.Task, plan: str) -> Any:
        repo = _UowTaskRepo(self._uow) if self._uow else None
        base = _ac.Checkpointer(uow_factory=self._uow, default_keep_last=5)
        ckpt: Any = base
        if self._shutdown is not None:
            ckpt = _sd.ShutdownCheckpointer(base, tid, self._shutdown.stop_event)
        return self._factory.create_bundle(
            task_id=tid,
            mode=task.mode,
            user_plan=plan,
            budget=task.budget,
            task_repo=repo,
            checkpointer=ckpt,
        )

    async def _execute_locked(
        self, env: _q.QueueEnvelope, row: Any, plan: str
    ) -> TaskRunOutcome:
        tid, mt = str(env.task_id), env.message_type
        token = _ac.CancelToken(tid)
        self._active_tokens[tid] = token
        ln = _ac.CancelListener(token, self._redis) if self._redis else None
        task = _row_to_task(row)
        built = self._build_bundle(tid, task, plan)
        hb = _hb.TaskHeartbeat(tid, interval_seconds=self._hb_s, uow_factory=self._uow)
        started_at = _cc.utc_now()
        try:
            if ln is not None:
                await ln.start()
            async with hb, self._metrics.track_task(enqueued_at=env.enqueued_at):
                res = await self._run_or_resume(built.runtime, env, task, token)
            await self._sync_db_status(tid, res.status, spent_usd=res.spent_usd)
            dur = max(0.0, (_cc.utc_now() - started_at).total_seconds())
            self._metrics.record_task_outcome(res.status.value, duration_seconds=dur)
            return TaskRunOutcome(
                tid,
                mt,
                res.status,
                False,
                res.paused_reason,
                res.summary,
                res.steps_executed,
                res.spent_usd,
            )
        except _sd.WorkerDrainInterrupt as d:
            self._metrics.record_resume()
            st = _tk.TaskStatus.running
            return TaskRunOutcome(tid, mt, st, False, "worker_shutdown", "", d.step_seq)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            if token.is_cancelled:
                # task.cancel already stored the final state; a late write that
                # collides with it must not turn the outcome into a failure.
                st = _tk.TaskStatus.cancelled
                return TaskRunOutcome(tid, mt, st, reason=token.reason)
            err = {"error": {"code": "INTERNAL_ERROR", "message": str(exc)}}
            pl = _evl.TaskFailed.model_validate(err).model_dump(mode="json")
            st = _tk.TaskStatus.failed
            await self._sync_db_status(tid, st, ev=(_evb.EventType.task_failed, pl))
            self._metrics.record_task_outcome("failed")
            return TaskRunOutcome(tid, mt, st, summary=str(exc))
        finally:
            self._active_tokens.pop(tid, None)
            if ln is not None:
                with contextlib.suppress(Exception):
                    await ln.stop()

    async def handle(self, envelope: _q.QueueEnvelope) -> TaskRunOutcome:
        """Dispatch one QueueEnvelope to cancel or run/resume an owned task."""
        tid, mt = str(envelope.task_id), envelope.message_type
        set_task_id(tid)
        set_trace_id(envelope.trace_id)
        if mt == _q.QueueMessageType.task_cancel:
            return await self._handle_cancel(envelope)
        row, plan = None, "free"
        if self._uow is not None:
            async with self._uow() as uow:
                if (row := await uow.tasks.get(tid)) is not None:
                    user = await uow.users.get(str(row.user_id))
                    plan = str(getattr(user, "plan_id", "free") or "free")
        if row is None:
            code = _ce.ErrorCode.NOT_FOUND_TASK
            raise _ce.AppError(code, f"Task {tid!r} not found.", retryable=False)
        cur = _tk.TaskStatus(str(row.status))
        if cur in _tk.TERMINAL_TASK_STATUSES:
            return TaskRunOutcome(tid, mt, cur, skipped=True, reason="already_terminal")
        if self._lock is None:
            return await self._execute_locked(envelope, row, plan)
        async with self._lock.hold(tid, worker_id=self._worker_id):
            return await self._execute_locked(envelope, row, plan)
