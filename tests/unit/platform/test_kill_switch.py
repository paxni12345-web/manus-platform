"""Unit tests for `packages.platform.kill_switch`."""

from __future__ import annotations

import pytest

from packages.platform.kill_switch import KillSwitch


@pytest.mark.asyncio
async def test_kill_switch_blocks_new_tasks_and_tools() -> None:
    ks = KillSwitch()
    assert await ks.is_task_creation_allowed() is True
    await ks.set_new_tasks_disabled(True, reason="incident")
    assert await ks.is_task_creation_allowed() is False

    await ks.set_tool_disabled("shell_exec", disabled=True)
    assert await ks.is_tool_allowed("shell_exec") is False
    assert await ks.is_tool_allowed("file_read") is True
