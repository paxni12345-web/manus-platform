"""Unit tests for MacroRecorder."""

from __future__ import annotations

from packages.contracts.gui import GuiActionKind, GuiActionSpec
from packages.gui_agent.planner.macro_recorder import MacroRecorder


def test_records_successful_steps_with_variables_and_skips_failures() -> None:
    recorder = MacroRecorder()
    assert recorder.record_step(
        GuiActionSpec(kind=GuiActionKind.click, x=50, y=60),
        ok=True,
        expected_ocr="New Invoice",
    )
    assert not recorder.record_step(
        GuiActionSpec(kind=GuiActionKind.click, x=0, y=0),
        ok=False,
    )
    assert recorder.record_step(
        GuiActionSpec(kind=GuiActionKind.type, text="ACME Corp"),
        ok=True,
        variable_key="customer_name",
    )

    macro = recorder.finalize("create_invoice")
    assert len(macro.steps) == 2
    assert macro.variables == ("customer_name",)
    assert macro.steps[1].action.text == "{{customer_name}}"
