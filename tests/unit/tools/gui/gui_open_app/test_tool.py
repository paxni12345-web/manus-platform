"""Unit tests for packages.tools.gui.gui_open_app."""

from __future__ import annotations

import pytest

from packages.contracts.gui import GuiActionKind, GuiActionOutcome, GuiActionSpec
from packages.tools.base import ToolContext
from packages.tools.errors import PolicyDenied, SandboxUnavailable
from packages.tools.gui.gui_open_app.tool import GuiOpenAppTool, build_tool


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
async def test_gui_open_app_allows_listed_app() -> None:
    executor = _FakeGuiExecutor()
    ctx = ToolContext(task_id="t1", extra={"gui_executor": executor})
    tool = GuiOpenAppTool()

    res = await tool.run({"app_name": "Writer", "args": ["/workspace/doc.odt"]}, ctx)
    assert res.ok is True
    assert executor.calls[0][1].kind == GuiActionKind.open_app
    assert executor.calls[0][1].text == "writer"
    assert executor.calls[0][1].keys == ("/workspace/doc.odt",)


@pytest.mark.asyncio
async def test_gui_open_app_denies_unlisted_app() -> None:
    executor = _FakeGuiExecutor()
    ctx = ToolContext(task_id="t1", extra={"gui_executor": executor})
    with pytest.raises(PolicyDenied, match="allowlist"):
        await build_tool().run({"app_name": "rm_rf_tool"}, ctx)


@pytest.mark.asyncio
async def test_gui_open_app_requires_executor() -> None:
    with pytest.raises(SandboxUnavailable):
        await build_tool().run({"app_name": "firefox"}, ToolContext(task_id="t2"))
