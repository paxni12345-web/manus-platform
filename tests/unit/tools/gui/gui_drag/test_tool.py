"""Unit tests for packages.tools.gui.gui_drag."""

from __future__ import annotations

import pytest

from packages.contracts.gui import GuiActionKind, GuiActionOutcome, GuiActionSpec
from packages.tools.base import ToolContext
from packages.tools.errors import SandboxUnavailable, ToolArgumentError
from packages.tools.gui.gui_drag.tool import GuiDragTool, build_tool


class _FakeGuiExecutor:
    def __init__(self, outcome: GuiActionOutcome | None = None) -> None:
        self.outcome = outcome or GuiActionOutcome(ok=True)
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
async def test_gui_drag_executes_coordinates() -> None:
    executor = _FakeGuiExecutor()
    ctx = ToolContext(task_id="t1", extra={"gui_executor": executor})
    tool = GuiDragTool()

    res = await tool.run({"from_x": 10, "from_y": 20, "to_x": 300, "to_y": 400}, ctx)
    assert res.ok is True
    assert executor.calls[0][1].kind == GuiActionKind.drag
    assert executor.calls[0][1].x == 10
    assert executor.calls[0][1].to_x == 300


@pytest.mark.asyncio
async def test_gui_drag_rejects_negative_coordinates() -> None:
    executor = _FakeGuiExecutor()
    ctx = ToolContext(task_id="t1", extra={"gui_executor": executor})
    with pytest.raises(ToolArgumentError):
        await build_tool().run({"from_x": -1, "from_y": 0, "to_x": 10, "to_y": 10}, ctx)


@pytest.mark.asyncio
async def test_gui_drag_requires_executor() -> None:
    with pytest.raises(SandboxUnavailable):
        await build_tool().run(
            {"from_x": 0, "from_y": 0, "to_x": 10, "to_y": 10},
            ToolContext(task_id="t2"),
        )
