"""Periodic DB task heartbeat updater for active worker executions.

Callers: apps.worker.runner, worker unit tests, stale-recovery coordination.
Constraints: Touches last_heartbeat_at on interval; stops promptly on exit/cancel.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import Awaitable, Callable
from datetime import datetime
from types import TracebackType
from typing import Any, Final, Protocol, runtime_checkable

from packages.contracts.common import utc_now

DEFAULT_HEARTBEAT_INTERVAL_SECONDS: Final[float] = 10.0
logger = logging.getLogger(__name__)


@runtime_checkable
class HeartbeatRepoPort(Protocol):
    """Minimal repository port supporting ``touch_heartbeat``."""

    async def touch_heartbeat(
        self, task_id: str, *, now: datetime | None = None
    ) -> bool: ...


TouchFn = Callable[[str, datetime], Awaitable[bool] | bool]
UowFactory = Callable[[], Any]


async def _maybe_await(value: Any) -> Any:
    if asyncio.isfuture(value) or hasattr(value, "__await__"):
        return await value
    return value


class TaskHeartbeat:
    """Updates ``tasks.last_heartbeat_at`` periodically while a worker runs a task."""

    def __init__(
        self,
        task_id: str,
        *,
        interval_seconds: float = DEFAULT_HEARTBEAT_INTERVAL_SECONDS,
        uow_factory: UowFactory | None = None,
        task_repo: HeartbeatRepoPort | None = None,
        touch_fn: TouchFn | None = None,
        clock: Callable[[], datetime] = utc_now,
        on_error: Callable[[Exception], Any] | None = None,
    ) -> None:
        cleaned = task_id.strip()
        if not cleaned:
            raise ValueError("task_id must not be empty")
        if interval_seconds <= 0:
            raise ValueError("interval_seconds must be positive")
        self._task_id = cleaned
        self._interval_s = float(interval_seconds)
        self._uow_factory = uow_factory
        self._task_repo = task_repo
        self._touch_fn = touch_fn
        self._clock = clock
        self._on_error = on_error
        self._stop_event = asyncio.Event()
        self._bg_task: asyncio.Task[None] | None = None
        self.beat_count: int = 0
        self.consecutive_failures: int = 0
        self.last_beat_at: datetime | None = None

    @property
    def task_id(self) -> str:
        """Task identifier being heartbeated."""
        return self._task_id

    @property
    def is_running(self) -> bool:
        """Return True while the periodic background loop is active."""
        return self._bg_task is not None and not self._bg_task.done()

    async def _write_heartbeat(self, now: datetime) -> bool:
        if self._touch_fn is not None:
            return bool(await _maybe_await(self._touch_fn(self._task_id, now)))
        if self._task_repo is not None:
            return bool(await self._task_repo.touch_heartbeat(self._task_id, now=now))
        if self._uow_factory is not None:
            async with self._uow_factory() as uow:
                return bool(await uow.tasks.touch_heartbeat(self._task_id, now=now))
        return False

    async def beat_once(self) -> bool:
        """Persist a single heartbeat timestamp without raising transient DB errors."""
        now = self._clock()
        try:
            updated = await self._write_heartbeat(now)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            self.consecutive_failures += 1
            logger.warning(
                "Heartbeat update failed for task %s (%d consecutive): %s",
                self._task_id,
                self.consecutive_failures,
                exc,
            )
            if self._on_error is not None:
                with contextlib.suppress(Exception):
                    await _maybe_await(self._on_error(exc))
            return False
        self.consecutive_failures = 0
        self.beat_count += 1
        self.last_beat_at = now
        return updated

    async def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                await asyncio.wait_for(
                    self._stop_event.wait(), timeout=self._interval_s
                )
                break
            except TimeoutError:
                if self._stop_event.is_set():
                    break
                await self.beat_once()

    def start(self) -> asyncio.Task[None]:
        """Start background heartbeat loop idempotently and return its asyncio.Task."""
        if self._bg_task is None or self._bg_task.done():
            self._stop_event.clear()
            self._bg_task = asyncio.create_task(
                self._run_loop(), name=f"heartbeat:{self._task_id}"
            )
        return self._bg_task

    async def stop(self) -> None:
        """Signal loop termination and wait until background task completely stops."""
        self._stop_event.set()
        task = self._bg_task
        if task is not None:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            self._bg_task = None

    async def __aenter__(self) -> TaskHeartbeat:
        await self.beat_once()
        self.start()
        return self

    async def __aexit__(
        self,
        _exc_type: type[BaseException] | None,
        _exc_val: BaseException | None,
        _exc_tb: TracebackType | None,
    ) -> None:
        await self.stop()


__all__ = [
    "DEFAULT_HEARTBEAT_INTERVAL_SECONDS",
    "HeartbeatRepoPort",
    "TaskHeartbeat",
]
