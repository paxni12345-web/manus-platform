"""Unit tests for packages.tools.gui.gui_read_screen."""

from __future__ import annotations

import pytest

from packages.contracts.gui import GuiActionOutcome, GuiActionSpec
from packages.tools.base import ToolContext
from packages.tools.errors import SandboxUnavailable
from packages.tools.gui.gui_read_screen.tool import GuiReadScreenTool, build_tool


class _FakeGuiExecutor:
    def __init__(self, screen_text: str) -> None:
        self.screen_text = screen_text

    async def execute_gui_action(
        self, session_id: str, action: GuiActionSpec
    ) -> GuiActionOutcome:
        return GuiActionOutcome(ok=True)

    async def find_element(self, session_id: str, description: str) -> str | None:
        return None

    async def read_screen(self, session_id: str) -> str:
        return self.screen_text


@pytest.mark.asyncio
async def test_gui_read_screen_wraps_and_truncates() -> None:
    executor = _FakeGuiExecutor("A" * 250)
    ctx = ToolContext(task_id="t1", extra={"gui_executor": executor})
    tool = GuiReadScreenTool()

    res = await tool.run({"max_chars": 100}, ctx)
    assert res.ok is True
    assert isinstance(res.output, dict)
    assert res.output["char_count"] == 100
    assert res.output["truncated"] is True
    assert '<tool_result untrusted="true"' in res.output["content"]


@pytest.mark.asyncio
async def test_gui_read_screen_requires_executor() -> None:
    with pytest.raises(SandboxUnavailable):
        await build_tool().run({}, ToolContext(task_id="t2"))
