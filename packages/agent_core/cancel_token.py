"""Cooperative async cancellation token and Redis Pub/Sub cancel listener.
Callers: Agent loop, step_runner, sandbox/LLM wrappers, and worker runner.
Constraints: Aborts waits promptly without coroutine leaks; zero apps.* imports.
"""

from __future__ import annotations

import asyncio
import contextlib
import inspect
import json
import logging
from collections.abc import Awaitable, Callable, Mapping
from typing import Any

from packages.contracts.common import TaskId
from packages.contracts.events.lifecycle import TaskCancelled
from packages.contracts.task import TaskStatus

CancelCallback = Callable[[str], Awaitable[Any] | Any]
logger = logging.getLogger(__name__)
DEFAULT_CANCEL_REASON = "user_requested"


def cancel_channel(task_id: TaskId | str) -> str:
    """Return canonical Redis Pub/Sub cancellation channel for task_id."""
    return f"task:{task_id}:cancel"


def parse_cancel_message(raw: object) -> str:
    """Extract a cancellation reason string from a Redis Pub/Sub frame or payload."""
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8", errors="replace")
    if isinstance(raw, str) and (text := raw.strip()):
        with contextlib.suppress(json.JSONDecodeError, TypeError):
            if isinstance(parsed := json.loads(text), Mapping | str):
                raw = parsed
    if isinstance(raw, Mapping):
        if "type" in raw and "data" in raw:
            return parse_cancel_message(raw["data"])
        raw = str(r) if (r := raw.get("reason")) else ""
    res = raw.strip() if isinstance(raw, str) else ""
    return res or DEFAULT_CANCEL_REASON


class TaskCancelledError(Exception):
    """Raised when cooperative execution detects task cancellation."""

    def __init__(self, task_id: TaskId | str, reason: str = "") -> None:
        self.task_id, self.code = str(task_id), "TASK_CANCELLED"
        self.reason = reason or DEFAULT_CANCEL_REASON
        super().__init__(f"Task {self.task_id!r} cancelled ({self.reason})")

    def to_payload(self) -> TaskCancelled:
        """Build canonical TaskCancelled event payload for emission."""
        return TaskCancelled(reason=self.reason)


async def _cancel_tasks(*tasks: asyncio.Task[Any] | None) -> None:
    live = [t for t in tasks if t is not None and not t.done()]
    for t in live:
        t.cancel()
    if live:
        await asyncio.gather(*live, return_exceptions=True)


class CancelToken:
    """Async cooperative cancellation primitive with sync/async cleanup hooks."""

    def __init__(
        self, task_id: TaskId | str, *, reason: str = DEFAULT_CANCEL_REASON
    ) -> None:
        self.task_id, self._default_reason = str(task_id), reason
        self.is_cancelled = False
        self.reason: str | None = None
        self._event = asyncio.Event()
        self._callbacks: list[CancelCallback] = []
        self._fired: set[int] = set()
        self._bg_tasks: set[asyncio.Task[Any]] = set()

    def on_cancel(self, callback: CancelCallback) -> None:
        """Register a sync or async cleanup callback invoked once on cancellation."""
        self._callbacks.append(callback)
        if self.is_cancelled:
            self._invoke_sync(callback, self.reason or self._default_reason)

    def _call_cb(self, cb: CancelCallback, reason: str) -> Any:
        self._fired.add(id(cb))
        try:
            return cb(reason)
        except Exception as exc:
            logger.warning("Cancel hook failed for %s: %s", self.task_id, exc)
            return None

    def _invoke_sync(self, cb: CancelCallback, reason: str) -> None:
        loop: asyncio.AbstractEventLoop | None = None
        with contextlib.suppress(RuntimeError):
            loop = asyncio.get_running_loop()
        if id(cb) in self._fired or (loop is None and inspect.iscoroutinefunction(cb)):
            return
        res = self._call_cb(cb, reason)
        if inspect.isawaitable(res) and loop is not None:
            t = asyncio.ensure_future(res)
            self._bg_tasks.add(t)
            t.add_done_callback(self._bg_tasks.discard)
        elif inspect.iscoroutine(res):
            res.close()

    def trigger(self, reason: str | None = None) -> bool:
        """Synchronously trigger cancellation; returns True on first activation."""
        if self.is_cancelled:
            return False
        self.is_cancelled = True
        self.reason = (reason or self._default_reason).strip() or DEFAULT_CANCEL_REASON
        self._event.set()
        for cb in list(self._callbacks):
            self._invoke_sync(cb, self.reason)
        return True

    async def flush_hooks(self) -> None:
        """Await any deferred async cleanup hooks and running hook tasks."""
        why = self.reason or self._default_reason
        for cb in list(self._callbacks):
            if id(cb) not in self._fired:
                if inspect.isawaitable(res := self._call_cb(cb, why)):
                    await res
        if self._bg_tasks:
            await asyncio.gather(*list(self._bg_tasks), return_exceptions=True)

    async def cancel(self, reason: str | None = None) -> bool:
        """Trigger cancellation asynchronously and await cleanup hooks."""
        newly = self.trigger(reason)
        await self.flush_hooks()
        return newly

    def raise_if_cancelled(self) -> None:
        """Raise TaskCancelledError if cancellation has already been triggered."""
        if self.is_cancelled:
            raise TaskCancelledError(self.task_id, self.reason or self._default_reason)

    async def wait(self) -> str:
        """Block until cancelled and return the cancellation reason."""
        await self._event.wait()
        return self.reason or self._default_reason

    async def check_db(self, task_repo: Any) -> bool:
        """Check TaskRepository and trigger token if DB status is cancelled."""
        if not self.is_cancelled:
            row = await task_repo.get(self.task_id)
            if getattr(row, "status", None) in {TaskStatus.cancelled, "cancelled"}:
                await self.cancel("task_cancelled_in_db")
        return self.is_cancelled

    async def run_with_cancel[T](self, awaitable: Awaitable[T]) -> T:
        """Await an operation while racing against cooperative cancellation."""
        if self.is_cancelled:
            if inspect.iscoroutine(awaitable):
                awaitable.close()
            await self.flush_hooks()
            self.raise_if_cancelled()
        work = asyncio.ensure_future(awaitable)
        waiter = asyncio.create_task(self.wait())
        try:
            await asyncio.wait({work, waiter}, return_when=asyncio.FIRST_COMPLETED)
            if self.is_cancelled or waiter.done():
                await _cancel_tasks(work)
                await self.flush_hooks()
                self.raise_if_cancelled()
            return work.result()
        finally:
            await _cancel_tasks(waiter, work)


class CancelListener:
    """Async Redis Pub/Sub listener driving a CancelToken on cancel messages."""

    def __init__(
        self,
        token: CancelToken,
        redis_client: Any = None,
        *,
        pubsub: Any = None,
        poll_interval_s: float = 0.05,
    ) -> None:
        self._token, self._redis, self._pubsub = token, redis_client, pubsub
        self._poll_s, self._channel = poll_interval_s, cancel_channel(token.task_id)
        self._subscribed, self._stopped = False, False
        self._task: asyncio.Task[None] | None = None

    async def _subscribe(self) -> Any:
        if self._pubsub is None:
            if self._redis is None:
                raise ValueError("CancelListener requires redis_client or pubsub")
            self._pubsub = self._redis.pubsub()
        if not self._subscribed:
            await self._pubsub.subscribe(self._channel)
            self._subscribed = True
        return self._pubsub

    async def listen_once(self, *, wait_s: float = 0.05) -> bool:
        """Poll Pub/Sub once and trigger the CancelToken if cancel arrives."""
        ps = await self._subscribe()
        msg = await ps.get_message(ignore_subscribe_messages=True, timeout=wait_s)
        mt = msg.get("type", "message") if isinstance(msg, Mapping) else "message"
        if msg is None or mt != "message":
            return False
        await self._token.cancel(parse_cancel_message(msg))
        return True

    async def _run_loop(self) -> None:
        while not self._stopped and not self._token.is_cancelled:
            try:
                if await self.listen_once(wait_s=self._poll_s):
                    return
            except Exception as exc:
                logger.warning("Cancel listener error for %s: %s", self._channel, exc)
                await asyncio.sleep(self._poll_s)

    async def start(self) -> None:
        """Subscribe to cancel channel and start background listening."""
        await self._subscribe()
        if self._task is None or self._task.done():
            self._stopped, self._task = False, asyncio.create_task(self._run_loop())

    async def stop(self) -> None:
        """Stop listener loop and release Pub/Sub resources cleanly."""
        self._stopped = True
        await _cancel_tasks(self._task)
        self._task = None
        if (ps := self._pubsub) is not None:
            with contextlib.suppress(Exception):
                if self._subscribed:
                    await ps.unsubscribe(self._channel)
                await (getattr(ps, "aclose", None) or ps.close)()
            self._subscribed = False

    async def __aenter__(self) -> CancelListener:
        await self.start()
        return self

    async def __aexit__(self, *_exc: object) -> None:
        await self.stop()


__all__ = (
    "CancelListener CancelToken TaskCancelledError cancel_channel parse_cancel_message"
).split()
