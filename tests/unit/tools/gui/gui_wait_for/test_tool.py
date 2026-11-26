"""Unit tests for packages.tools.gui.gui_wait_for."""

from __future__ import annotations

import pytest

from packages.contracts.errors import ErrorCode
from packages.contracts.gui import GuiActionOutcome, GuiActionSpec
from packages.tools.base import ToolContext
from packages.tools.errors import SandboxUnavailable, ToolArgumentError
from packages.tools.gui.gui_wait_for.tool import GuiWaitForTool, build_tool


class _FakeGuiExecutor:
    def __init__(
        self, screens: list[str], refs: list[str | None] | None = None
    ) -> None:
        self.screens = list(screens)
        self.refs = list(refs or [])
        self.read_count = 0

    async def execute_gui_action(
        self, session_id: str, action: GuiActionSpec
    ) -> GuiActionOutcome:
        return GuiActionOutcome(ok=True)

    async def find_element(self, session_id: str, description: str) -> str | None:
        if self.refs:
            return self.refs.pop(0)
        return None

    async def read_screen(self, session_id: str) -> str:
        self.read_count += 1
        if len(self.screens) > 1:
            return self.screens.pop(0)
        return self.screens[0] if self.screens else ""


@pytest.mark.asyncio
async def test_gui_wait_for_succeeds_when_text_appears() -> None:
    executor = _FakeGuiExecutor(["Loading...", "Document Ready"])
    ctx = ToolContext(task_id="t1", extra={"gui_executor": executor})
    tool = GuiWaitForTool()

    res = await tool.run(
        {"text": "Ready", "timeout_s": 1.0, "poll_interval_s": 0.01}, ctx
    )
    assert res.ok is True
    assert isinstance(res.output, dict)
    assert res.output["matched"] is True
    assert res.output["attempts"] == 2


@pytest.mark.asyncio
async def test_gui_wait_for_times_out() -> None:
    executor = _FakeGuiExecutor(["Still loading"])
    ctx = ToolContext(task_id="t1", extra={"gui_executor": executor})
    res = await build_tool().run(
        {"text": "Complete", "timeout_s": 0.03, "poll_interval_s": 0.01}, ctx
    )
    assert res.ok is False
    assert res.error is not None
    assert res.error.code == ErrorCode.TOOL_TIMEOUT


@pytest.mark.asyncio
async def test_gui_wait_for_validates_args_and_executor() -> None:
    executor = _FakeGuiExecutor([""])
    ctx = ToolContext(task_id="t1", extra={"gui_executor": executor})
    with pytest.raises(ToolArgumentError):
        await build_tool().run({}, ctx)

    with pytest.raises(SandboxUnavailable):
        await build_tool().run({"text": "ok"}, ToolContext(task_id="t2"))
