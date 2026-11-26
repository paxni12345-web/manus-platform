"""Unit tests for packages.tools.gui.gui_find_element."""

from __future__ import annotations

import pytest

from packages.contracts.gui import GuiActionOutcome, GuiActionSpec
from packages.tools.base import ToolContext
from packages.tools.errors import SandboxUnavailable
from packages.tools.gui.gui_find_element.tool import GuiFindElementTool, build_tool


class _FakeGuiExecutor:
    def __init__(self, ref: str | None = "a11y://button/Save") -> None:
        self.ref = ref
        self.queries: list[tuple[str, str]] = []

    async def execute_gui_action(
        self, session_id: str, action: GuiActionSpec
    ) -> GuiActionOutcome:
        return GuiActionOutcome(ok=True)

    async def find_element(self, session_id: str, description: str) -> str | None:
        self.queries.append((session_id, description))
        return self.ref

    async def read_screen(self, session_id: str) -> str:
        return ""


@pytest.mark.asyncio
async def test_gui_find_element_returns_ref_and_missing() -> None:
    executor = _FakeGuiExecutor("a11y://button/ExportPDF")
    ctx = ToolContext(task_id="t1", extra={"gui_executor": executor})
    tool = GuiFindElementTool()

    res = await tool.run({"description": "Export as PDF button"}, ctx)
    assert res.ok is True
    assert isinstance(res.output, dict)
    assert res.output["found"] is True
    assert res.output["target_ref"] == "a11y://button/ExportPDF"

    executor_missing = _FakeGuiExecutor(None)
    ctx_missing = ToolContext(task_id="t1", extra={"gui_executor": executor_missing})
    res_missing = await build_tool().run({"description": "Missing"}, ctx_missing)
    assert res_missing.ok is True
    assert isinstance(res_missing.output, dict)
    assert res_missing.output["found"] is False


@pytest.mark.asyncio
async def test_gui_find_element_requires_executor() -> None:
    with pytest.raises(SandboxUnavailable):
        await build_tool().run({"description": "Save"}, ToolContext(task_id="t2"))
