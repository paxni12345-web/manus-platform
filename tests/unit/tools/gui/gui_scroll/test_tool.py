"""Unit tests for packages.tools.gui.gui_scroll."""

from __future__ import annotations

import pytest

from packages.contracts.gui import GuiActionKind, GuiActionOutcome, GuiActionSpec
from packages.tools.base import ToolContext
from packages.tools.errors import SandboxUnavailable, ToolArgumentError
from packages.tools.gui.gui_scroll.tool import GuiScrollTool, build_tool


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
async def test_gui_scroll_executes_direction_and_amount() -> None:
    executor = _FakeGuiExecutor()
    ctx = ToolContext(task_id="t1", extra={"gui_executor": executor})
    tool = GuiScrollTool()

    res = await tool.run({"direction": "up", "amount": 5, "x": 400, "y": 300}, ctx)
    assert res.ok is True
    assert executor.calls[0][1].kind == GuiActionKind.scroll
    assert executor.calls[0][1].direction == "up"
    assert executor.calls[0][1].amount == 5


@pytest.mark.asyncio
async def test_gui_scroll_rejects_partial_coordinates() -> None:
    executor = _FakeGuiExecutor()
    ctx = ToolContext(task_id="t1", extra={"gui_executor": executor})
    with pytest.raises(ToolArgumentError):
        await build_tool().run({"direction": "down", "x": 100}, ctx)


@pytest.mark.asyncio
async def test_gui_scroll_requires_executor() -> None:
    with pytest.raises(SandboxUnavailable):
        await build_tool().run({"direction": "down"}, ToolContext(task_id="t2"))
