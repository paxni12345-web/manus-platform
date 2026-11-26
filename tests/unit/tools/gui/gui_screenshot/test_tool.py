"""Unit tests for packages.tools.gui.gui_screenshot."""

from __future__ import annotations

import pytest

from packages.contracts.gui import (
    GuiActionKind,
    GuiActionOutcome,
    GuiActionSpec,
    GuiTakeoverTrigger,
)
from packages.tools.base import ToolContext
from packages.tools.errors import SandboxUnavailable
from packages.tools.gui.gui_screenshot.tool import GuiScreenshotTool, build_tool


class _FakeGuiExecutor:
    def __init__(self, outcome: GuiActionOutcome | None = None) -> None:
        self.outcome = outcome or GuiActionOutcome(
            ok=True,
            masked=True,
            ocr_text="Hello GUI",
            screenshot_ref="s3://bucket/screen-1.png",
        )
        self.calls: list[tuple[str, GuiActionSpec]] = []

    async def execute_gui_action(
        self, session_id: str, action: GuiActionSpec
    ) -> GuiActionOutcome:
        self.calls.append((session_id, action))
        return self.outcome

    async def find_element(self, session_id: str, description: str) -> str | None:
        return None

    async def read_screen(self, session_id: str) -> str:
        return self.outcome.ocr_text


@pytest.mark.asyncio
async def test_gui_screenshot_captures_masked_screen() -> None:
    executor = _FakeGuiExecutor()
    ctx = ToolContext(
        task_id="task-1",
        extra={"gui_executor": executor, "gui_session_id": "sess-1"},
    )
    tool = GuiScreenshotTool()

    res = await tool.run({"mask_sensitive": True, "include_ocr": True}, ctx)
    assert res.ok is True
    assert isinstance(res.output, dict)
    assert res.output["masked"] is True
    assert res.output["screenshot_ref"] == "s3://bucket/screen-1.png"
    assert '<tool_result untrusted="true"' in res.output["ocr_content"]
    assert executor.calls[0][0] == "sess-1"
    assert executor.calls[0][1].kind == GuiActionKind.screenshot
    assert executor.calls[0][1].amount == 1


@pytest.mark.asyncio
async def test_gui_screenshot_triggers_takeover_pause() -> None:
    executor = _FakeGuiExecutor(
        GuiActionOutcome(
            ok=True,
            takeover_required=GuiTakeoverTrigger.login,
            screenshot_ref="s3://bucket/login.png",
        )
    )
    ctx = ToolContext(task_id="task-2", extra={"gui_executor": executor})
    tool = build_tool()

    res = await tool.run({}, ctx)
    assert res.ok is True
    assert res.pause_signal is not None
    assert res.pause_signal.reason == "takeover_required"
    assert res.pause_signal.action == "login"


@pytest.mark.asyncio
async def test_gui_screenshot_requires_executor() -> None:
    ctx = ToolContext(task_id="task-3")
    with pytest.raises(SandboxUnavailable):
        await build_tool().run({}, ctx)
