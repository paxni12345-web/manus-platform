"""Unit tests for packages.tools.gui.gui_type."""

from __future__ import annotations

import pytest

from packages.contracts.gui import GuiActionKind, GuiActionOutcome, GuiActionSpec
from packages.tools.base import ToolContext
from packages.tools.errors import SandboxUnavailable, ToolArgumentError
from packages.tools.gui.gui_type.tool import GuiTypeTool, build_tool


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
async def test_gui_type_thai_text_and_keys() -> None:
    executor = _FakeGuiExecutor()
    ctx = ToolContext(task_id="t1", extra={"gui_executor": executor})
    tool = GuiTypeTool()

    res_text = await tool.run({"text": "สวัสดีครับ", "target_ref": "input-1"}, ctx)
    assert res_text.ok is True
    assert executor.calls[0][1].kind == GuiActionKind.type
    assert executor.calls[0][1].text == "สวัสดีครับ"

    res_key = await tool.run({"keys": ["Control_L", "s"]}, ctx)
    assert res_key.ok is True
    assert executor.calls[1][1].kind == GuiActionKind.key
    assert executor.calls[1][1].keys == ("Control_L", "s")


@pytest.mark.asyncio
async def test_gui_type_requires_text_or_keys() -> None:
    executor = _FakeGuiExecutor()
    ctx = ToolContext(task_id="t1", extra={"gui_executor": executor})
    with pytest.raises(ToolArgumentError):
        await build_tool().run({}, ctx)


@pytest.mark.asyncio
async def test_gui_type_requires_executor() -> None:
    with pytest.raises(SandboxUnavailable):
        await build_tool().run({"text": "abc"}, ToolContext(task_id="t2"))
