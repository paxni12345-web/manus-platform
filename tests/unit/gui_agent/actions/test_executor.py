"""Unit tests for `packages.gui_agent.actions.executor`."""

from __future__ import annotations

import asyncio

from packages.gui_agent.actions.executor import ActionExecutor
from packages.gui_agent.types import Action, ActionKind, Observation


class _HangingBackend:
    async def dispatch(self, action: Action) -> None:
        await asyncio.sleep(5.0)

    async def observe(self) -> Observation:
        return Observation(screenshot=b"obs")


class _FailingBackend:
    async def dispatch(self, action: Action) -> None:
        raise RuntimeError("x11 connection lost")

    async def observe(self) -> Observation:
        return Observation(screenshot=b"obs")


async def test_executor_returns_clear_error_on_timeout_and_failure() -> None:
    executor = ActionExecutor(timeout_seconds=0.05)
    act = Action(kind=ActionKind.click, x=10, y=20)

    timeout_res = await executor.execute(_HangingBackend(), act)
    assert timeout_res.ok is False
    assert timeout_res.error is not None
    assert "timed out" in timeout_res.error

    fail_res = await executor.execute(_FailingBackend(), act)
    assert fail_res.ok is False
    assert fail_res.error == "x11 connection lost"
