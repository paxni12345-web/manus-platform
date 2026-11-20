"""Graceful worker shutdown coordinator: drain step, checkpoint, requeue tasks.

Callers: apps.worker.main, apps.worker.consumer, apps.worker.runner.
Constraints: Stops accepting work on SIGTERM/SIGINT and prevents task loss.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import signal
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Final

from packages.contracts.common import TaskId
from packages.contracts.queue import QueueEnvelope, QueueMessageType

DEFAULT_DRAIN_TIMEOUT_SECONDS: Final[float] = 15.0
logger = logging.getLogger(__name__)

EnqueueFn = Callable[[QueueEnvelope], Awaitable[Any]]
AckFn = Callable[[str], Awaitable[Any]]
ReleaseIdempFn = Callable[[str], Awaitable[Any]]


class WorkerDrainInterrupt(BaseException):
    """Control-flow signal raised after current step checkpoint on worker shutdown."""

    def __init__(self, task_id: str, step_seq: int = 0) -> None:
        self.task_id, self.step_seq = task_id, step_seq
        super().__init__(f"Worker shutting down after checkpoint step {step_seq}")


@dataclass(slots=True)
class InFlightTask:
    """Tracks an active task executed by this worker for graceful handoff."""

    task_id: str
    envelope: QueueEnvelope
    async_task: asyncio.Task[Any] | None = None
    stream_message_id: str | None = None
    completed: bool = False
    requeued: bool = False
    checkpoint_hook: Callable[[], Awaitable[Any] | Any] | None = None


@dataclass(slots=True)
class ShutdownReport:
    """Structured outcome recorded after worker shutdown draining completes."""

    reason: str
    drained_task_ids: list[str] = field(default_factory=list)
    requeued_task_ids: list[str] = field(default_factory=list)
    timed_out_task_ids: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


async def _maybe_await(value: Any) -> Any:
    is_coro = asyncio.isfuture(value) or hasattr(value, "__await__")
    return await value if is_coro else value


class ShutdownCoordinator:
    """Coordinates SIGTERM/SIGINT handling, step draining, and queue handoff."""

    def __init__(
        self,
        *,
        enqueue_fn: EnqueueFn | None = None,
        ack_fn: AckFn | None = None,
        release_idempotency_fn: ReleaseIdempFn | None = None,
        drain_timeout_seconds: float = DEFAULT_DRAIN_TIMEOUT_SECONDS,
    ) -> None:
        self.stop_event = asyncio.Event()
        self._enqueue_fn, self._ack_fn = enqueue_fn, ack_fn
        self._release_idemp_fn = release_idempotency_fn
        self._drain_timeout_s = max(0.05, float(drain_timeout_seconds))
        self._in_flight: dict[str, InFlightTask] = {}
        self._hooks: list[Callable[[], Awaitable[Any] | Any]] = []
        self._registered_signals: list[signal.Signals] = []
        self.shutdown_reason: str | None = None
        self.last_signal: int | None = None

    @property
    def is_shutting_down(self) -> bool:
        """Return True once shutdown has been requested."""
        return self.stop_event.is_set()

    @property
    def accepting_work(self) -> bool:
        """Return True while the worker may still claim new messages."""
        return not self.stop_event.is_set()

    def configure_queue_hooks(
        self,
        *,
        enqueue_fn: EnqueueFn | None = None,
        ack_fn: AckFn | None = None,
        release_idempotency_fn: ReleaseIdempFn | None = None,
    ) -> None:
        """Attach or update queue requeue/ack callbacks after initialization."""
        self._enqueue_fn = enqueue_fn or self._enqueue_fn
        self._ack_fn = ack_fn or self._ack_fn
        self._release_idemp_fn = release_idempotency_fn or self._release_idemp_fn

    def register_task(
        self,
        task_id: str,
        envelope: QueueEnvelope,
        *,
        async_task: asyncio.Task[Any] | None = None,
        stream_message_id: str | None = None,
        checkpoint_hook: Callable[[], Awaitable[Any] | Any] | None = None,
    ) -> InFlightTask:
        """Register an active task for step-drain and queue-handoff protection."""
        handle = InFlightTask(
            task_id=str(task_id),
            envelope=envelope,
            async_task=async_task,
            stream_message_id=stream_message_id,
            checkpoint_hook=checkpoint_hook,
        )
        self._in_flight[handle.task_id] = handle
        return handle

    def mark_completed(self, task_id: str) -> None:
        """Mark an in-flight task as terminally finished (no requeue needed)."""
        if (handle := self._in_flight.pop(str(task_id), None)) is not None:
            handle.completed = True

    def request_shutdown(
        self, *, reason: str = "shutdown", sig: int | None = None
    ) -> None:
        """Signal the worker to stop accepting new work and begin step drain."""
        self.shutdown_reason = self.shutdown_reason or reason
        self.last_signal = sig if sig is not None else self.last_signal
        self.stop_event.set()
        logger.info("Worker shutdown requested (reason=%s, sig=%s)", reason, sig)

    def register_signals(
        self,
        loop: asyncio.AbstractEventLoop | None = None,
        *,
        signals: tuple[signal.Signals, ...] = (signal.SIGTERM, signal.SIGINT),
    ) -> None:
        """Install SIGTERM/SIGINT handlers triggering cooperative worker drain."""
        target = loop or asyncio.get_running_loop()
        for sig in signals:
            with contextlib.suppress(NotImplementedError, RuntimeError):

                def _on_sig(s: signal.Signals = sig) -> None:
                    self.request_shutdown(reason=s.name.lower(), sig=int(s))

                target.add_signal_handler(sig, _on_sig)
                self._registered_signals.append(sig)

    def unregister_signals(self, loop: asyncio.AbstractEventLoop | None = None) -> None:
        """Remove previously installed signal handlers cleanly."""
        target = loop
        if target is None:
            with contextlib.suppress(RuntimeError):
                target = asyncio.get_running_loop()
        if target is not None:
            for sig in self._registered_signals:
                with contextlib.suppress(RuntimeError, ValueError):
                    target.remove_signal_handler(sig)
        self._registered_signals.clear()

    async def _requeue_handle(
        self, handle: InFlightTask, reason: str, report: ShutdownReport
    ) -> None:
        if handle.completed or handle.requeued:
            return
        env, tid = handle.envelope, handle.task_id
        key = f"task.resume:{tid}:shutdown:{uuid.uuid4().hex[:8]}"
        next_env = QueueEnvelope(
            message_type=QueueMessageType.task_resume,
            task_id=TaskId(tid),
            idempotency_key=key,
            attempt=env.attempt + 1,
            trace_id=env.trace_id,
            payload={**dict(env.payload), "reason": reason},
            enqueued_at=datetime.now(UTC),
        )
        try:
            if self._release_idemp_fn is not None:
                await self._release_idemp_fn(env.idempotency_key)
            if self._enqueue_fn is not None:
                await self._enqueue_fn(next_env)
            if self._ack_fn is not None and handle.stream_message_id:
                await self._ack_fn(handle.stream_message_id)
            handle.requeued = True
            report.requeued_task_ids.append(tid)
        except Exception as exc:
            report.errors.append(f"requeue {tid}: {exc}")

    async def shutdown(
        self, *, reason: str = "shutdown", drain_timeout_seconds: float | None = None
    ) -> ShutdownReport:
        """Drain active tasks after step checkpoint, then requeue unfinished work."""
        self.request_shutdown(reason=reason)
        timeout_s = drain_timeout_seconds or self._drain_timeout_s
        handles = list(self._in_flight.values())
        report = ShutdownReport(reason=self.shutdown_reason or reason)
        running = [t for h in handles if (t := h.async_task) and not t.done()]
        if running:
            done, pending = await asyncio.wait(running, timeout=timeout_s)
            report.drained_task_ids.extend(
                h.task_id for h in handles if h.async_task in done
            )
            for task in pending:
                task.cancel()
            if pending:
                await asyncio.gather(*pending, return_exceptions=True)
        for h in handles:
            if h.completed and h.task_id not in report.drained_task_ids:
                report.drained_task_ids.append(h.task_id)
            elif not h.completed:
                if h.async_task and h.async_task.cancelled():
                    report.timed_out_task_ids.append(h.task_id)
                if h.checkpoint_hook is not None:
                    with contextlib.suppress(Exception):
                        await _maybe_await(h.checkpoint_hook())
                await self._requeue_handle(h, report.reason, report)
            self._in_flight.pop(h.task_id, None)
        for hook in list(self._hooks):
            with contextlib.suppress(Exception):
                await _maybe_await(hook())
        return report


class ShutdownCheckpointer:
    """Checkpointer proxy that aborts after persisting the step checkpoint on stop."""

    def __init__(self, inner: Any, task_id: str, stop_event: asyncio.Event) -> None:
        self._inner, self._tid, self._stop = inner, task_id, stop_event

    async def save(self, state: Any, **kw: Any) -> Any:
        ckpt = await self._inner.save(state, **kw)
        if self._stop.is_set():
            raise WorkerDrainInterrupt(self._tid, getattr(ckpt, "step_seq", 0))
        return ckpt

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)
