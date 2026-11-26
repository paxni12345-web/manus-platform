"""Unit tests for packages.tools.gui.gui_play_macro."""

from __future__ import annotations

import pytest

from packages.contracts.gui import (
    GuiActionKind,
    GuiActionOutcome,
    GuiActionSpec,
    GuiTakeoverTrigger,
)
from packages.tools.base import ToolContext
from packages.tools.errors import SandboxUnavailable, ToolArgumentError
from packages.tools.gui.gui_play_macro.tool import GuiPlayMacroTool, build_tool


class _FakeGuiExecutor:
    def __init__(self, outcomes: list[GuiActionOutcome] | None = None) -> None:
        self.outcomes = list(outcomes or [])
        self.calls: list[tuple[str, GuiActionSpec]] = []

    async def execute_gui_action(
        self, session_id: str, action: GuiActionSpec
    ) -> GuiActionOutcome:
        self.calls.append((session_id, action))
        if self.outcomes:
            return self.outcomes.pop(0)
        return GuiActionOutcome(ok=True)

    async def find_element(self, session_id: str, description: str) -> str | None:
        return None

    async def read_screen(self, session_id: str) -> str:
        return ""


@pytest.mark.asyncio
async def test_gui_play_macro_substitutes_variables() -> None:
    executor = _FakeGuiExecutor()
    ctx = ToolContext(
        task_id="t1",
        extra={
            "gui_executor": executor,
            "gui_macros": {
                "fill_form": [
                    {"kind": "click", "target_ref": "field-{field}"},
                    {"kind": "type", "text": "{value}"},
                ]
            },
        },
    )
    tool = GuiPlayMacroTool()

    res = await tool.run(
        {
            "macro_name": "fill_form",
            "variables": {"field": "email", "value": "user@example.com"},
        },
        ctx,
    )
    assert res.ok is True
    assert isinstance(res.output, dict)
    assert res.output["executed_steps"] == 2
    assert executor.calls[0][1].kind == GuiActionKind.click
    assert executor.calls[0][1].target_ref == "field-email"
    assert executor.calls[1][1].text == "user@example.com"


@pytest.mark.asyncio
async def test_gui_play_macro_pauses_on_takeover_and_validates() -> None:
    executor = _FakeGuiExecutor(
        [GuiActionOutcome(ok=True, takeover_required=GuiTakeoverTrigger.captcha)]
    )
    ctx = ToolContext(task_id="t1", extra={"gui_executor": executor})
    res = await build_tool().run(
        {"macro_name": "inline", "steps": [{"kind": "click", "x": 10, "y": 20}]},
        ctx,
    )
    assert res.ok is True
    assert res.pause_signal is not None
    assert res.pause_signal.action == "captcha"

    with pytest.raises(ToolArgumentError):
        await build_tool().run({"macro_name": "missing"}, ctx)

    with pytest.raises(SandboxUnavailable):
        await build_tool().run(
            {"macro_name": "inline", "steps": [{"kind": "screenshot"}]},
            ToolContext(task_id="t2"),
        )
