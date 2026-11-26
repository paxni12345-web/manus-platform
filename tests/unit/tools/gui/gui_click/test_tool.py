"""Unit tests for packages.tools.gui.gui_click."""

from __future__ import annotations

import pytest

from packages.contracts.gui import GuiActionKind, GuiActionOutcome, GuiActionSpec
from packages.tools.base import ToolContext
from packages.tools.errors import SandboxUnavailable, ToolArgumentError
from packages.tools.gui.gui_click.tool import GuiClickTool, build_tool


class _FakeGuiExecutor:
    def __init__(self, outcome: GuiActionOutcome | None = None) -> None:
        self.outcome = outcome or GuiActionOutcome(ok=True, screenshot_ref="s3://k.png")
        self.calls: list[tuple[str, GuiActionSpec]] = []

    async def execute_gui_action(
        self, session_id: str, action: GuiActionSpec
    ) -> GuiActionOutcome:
        self.calls.append((session_id, action))
        return self.outcome

    async def find_element(self, session_id: str, description: str) -> str | None:
        return None

    async def read_screen(self, session_id: str) -> str:
        return ""


@pytest.mark.asyncio
async def test_gui_click_ref_double_and_right() -> None:
    executor = _FakeGuiExecutor()
    ctx = ToolContext(task_id="t1", extra={"gui_executor": executor})
    tool = GuiClickTool()

    res_ref = await tool.run({"target_ref": "btn-save"}, ctx)
    assert res_ref.ok is True
    assert executor.calls[0][1].kind == GuiActionKind.click
    assert executor.calls[0][1].target_ref == "btn-save"

    res_dbl = await tool.run({"x": 100, "y": 200, "double": True}, ctx)
    assert res_dbl.ok is True
    assert executor.calls[1][1].kind == GuiActionKind.double_click

    res_right = await tool.run({"target_ref": "row-1", "button": "right"}, ctx)
    assert res_right.ok is True
    assert executor.calls[2][1].kind == GuiActionKind.right_click


@pytest.mark.asyncio
async def test_gui_click_rejects_invalid_targets() -> None:
    executor = _FakeGuiExecutor()
    ctx = ToolContext(task_id="t1", extra={"gui_executor": executor})
    tool = build_tool()

    with pytest.raises(ToolArgumentError):
        await tool.run({}, ctx)

    with pytest.raises(ToolArgumentError):
        await tool.run({"target_ref": "btn", "x": 10, "y": 20}, ctx)


@pytest.mark.asyncio
async def test_gui_click_failure_and_missing_executor() -> None:
    executor = _FakeGuiExecutor(GuiActionOutcome(ok=False, error="element obscured"))
    ctx = ToolContext(task_id="t1", extra={"gui_executor": executor})
    res = await build_tool().run({"x": 10, "y": 20}, ctx)
    assert res.ok is False
    assert res.error is not None
    assert "obscured" in res.error.message

    with pytest.raises(SandboxUnavailable):
        await build_tool().run({"x": 10, "y": 20}, ToolContext(task_id="t2"))
