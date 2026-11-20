"""Unit tests for packages/agent_core/cancel_token.py.

Covers: Cooperative mid-tool abort via run_with_cancel, sync/async on_cancel hooks,
DB cancellation detection, Pub/Sub frame parsing, and CancelListener cleanup.
"""

from __future__ import annotations

import asyncio
import json
import time
from types import SimpleNamespace
from typing import Any

import pytest

from packages.agent_core.cancel_token import (
    DEFAULT_CANCEL_REASON,
    CancelListener,
    CancelToken,
    TaskCancelledError,
    cancel_channel,
    parse_cancel_message,
)
from packages.contracts.common import new_task_id
from packages.contracts.task import TaskStatus


class _StubTaskRepo:
    def __init__(self, status: TaskStatus) -> None:
        self._status = status

    async def get(self, task_id: str) -> Any:
        return SimpleNamespace(id=task_id, status=self._status)


class _StubPubSub:
    def __init__(self, messages: list[Any] | None = None) -> None:
        self.subscribed: list[str] = []
        self.unsubscribed: list[str] = []
        self.closed = False
        self._queue: asyncio.Queue[Any] = asyncio.Queue()
        for m in messages or []:
            self._queue.put_nowait(m)

    async def subscribe(self, channel: str) -> None:
        self.subscribed.append(channel)

    async def get_message(
        self, *, ignore_subscribe_messages: bool = True, **kwargs: Any
    ) -> Any:
        _ = ignore_subscribe_messages
        wait_s = float(kwargs.get("timeout", 0.05))
        try:
            return await asyncio.wait_for(self._queue.get(), timeout=wait_s)
        except TimeoutError:
            return None

    async def unsubscribe(self, channel: str) -> None:
        self.unsubscribed.append(channel)

    async def aclose(self) -> None:
        self.closed = True


def test_parse_cancel_message_variants() -> None:
    """parse_cancel_message handles bytes, JSON objects, Pub/Sub frames, and empty."""
    tid = new_task_id()
    assert cancel_channel(tid) == f"task:{tid}:cancel"
    assert parse_cancel_message("manual_stop") == "manual_stop"
    assert parse_cancel_message(b'{"reason": "timeout"}') == "timeout"
    assert (
        parse_cancel_message({"type": "message", "data": b'{"reason": "ui_cancel"}'})
        == "ui_cancel"
    )
    assert parse_cancel_message(None) == DEFAULT_CANCEL_REASON
    assert parse_cancel_message("   ") == DEFAULT_CANCEL_REASON


async def test_hooks_run_once_and_late_hook_executes() -> None:
    """Sync/async hooks execute once even if one raises, and post-cancel hooks run."""
    tid = str(new_task_id())
    token = CancelToken(tid)
    calls: list[str] = []

    def bad_hook(_reason: str) -> None:
        raise RuntimeError("hook boom")

    async def async_hook(reason: str) -> None:
        await asyncio.sleep(0)
        calls.append(f"async:{reason}")

    token.on_cancel(bad_hook)
    token.on_cancel(async_hook)

    assert await token.cancel("user_abort") is True
    assert await token.cancel("ignored") is False
    assert calls == ["async:user_abort"]

    late_calls: list[str] = []
    token.on_cancel(lambda r: late_calls.append(r))
    assert late_calls == ["user_abort"]


async def test_cancel_mid_tool_aborts_fast_and_runs_cleanup() -> None:
    """Triggering CancelToken during a long await aborts promptly without leak."""
    tid = str(new_task_id())
    token = CancelToken(tid)
    cleanup_events: list[str] = []
    started = asyncio.Event()

    async def hook(reason: str) -> None:
        cleanup_events.append(f"hook:{reason}")

    token.on_cancel(hook)

    async def long_tool() -> str:
        started.set()
        try:
            await asyncio.sleep(5.0)
            return "never"
        finally:
            cleanup_events.append("tool_finally")

    async def cancel_soon() -> None:
        await started.wait()
        await asyncio.sleep(0.01)
        token.trigger("stop_mid_tool")

    canceller = asyncio.create_task(cancel_soon())
    t0 = time.monotonic()
    with pytest.raises(TaskCancelledError) as exc_info:
        await token.run_with_cancel(long_tool())
    elapsed = time.monotonic() - t0
    await canceller

    assert elapsed < 0.5
    assert exc_info.value.code == "TASK_CANCELLED"
    assert exc_info.value.to_payload().reason == "stop_mid_tool"
    assert "tool_finally" in cleanup_events
    assert "hook:stop_mid_tool" in cleanup_events


async def test_precancelled_token_closes_coro_and_check_db() -> None:
    """Pre-cancelled token aborts at once; check_db detects cancelled DB row."""
    tid = str(new_task_id())
    token = CancelToken(tid)
    assert await token.check_db(_StubTaskRepo(TaskStatus.running)) is False
    assert await token.check_db(_StubTaskRepo(TaskStatus.cancelled)) is True
    assert token.reason == "task_cancelled_in_db"

    ran = False

    async def skipped() -> None:
        nonlocal ran
        ran = True

    with pytest.raises(TaskCancelledError):
        await token.run_with_cancel(skipped())
    assert ran is False


async def test_cancel_listener_stub_pubsub_and_fake_redis(fake_redis: Any) -> None:
    """CancelListener reacts to Pub/Sub messages and cleans up on context exit."""
    tid1 = str(new_task_id())
    tok1 = CancelToken(tid1)
    msg = {"type": "message", "data": json.dumps({"reason": "pubsub_stop"})}
    ps = _StubPubSub([{"type": "subscribe", "data": 1}, msg])
    async with CancelListener(tok1, pubsub=ps, poll_interval_s=0.01):
        reason = await asyncio.wait_for(tok1.wait(), timeout=1.0)
    assert reason == "pubsub_stop"
    assert ps.unsubscribed == [cancel_channel(tid1)]
    assert ps.closed is True

    tid2 = str(new_task_id())
    tok2 = CancelToken(tid2)
    async with CancelListener(tok2, redis_client=fake_redis, poll_interval_s=0.01):
        await asyncio.sleep(0.02)
        await fake_redis.publish(cancel_channel(tid2), '{"reason": "redis_stop"}')
        reason2 = await asyncio.wait_for(tok2.wait(), timeout=1.0)
    assert reason2 == "redis_stop"
