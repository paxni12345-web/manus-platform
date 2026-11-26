"""Unit tests for MacroPlayer tolerance and model fallback."""

from __future__ import annotations

from packages.contracts.gui import GuiActionKind, GuiActionOutcome, GuiActionSpec
from packages.gui_agent.planner.macro_player import MacroPlayer
from packages.gui_agent.planner.macro_recorder import MacroRecorder


async def test_macro_player_tolerates_minor_ui_shift_and_falls_back_on_drift() -> None:
    recorder = MacroRecorder()
    recorder.record_step(
        GuiActionSpec(kind=GuiActionKind.click, x=10, y=20),
        ok=True,
        expected_ocr="Create New Invoice",
    )
    recorder.record_step(
        GuiActionSpec(kind=GuiActionKind.type, text="placeholder"),
        ok=True,
        variable_key="customer",
    )
    macro = recorder.finalize("invoice")

    executed: list[GuiActionSpec] = []

    async def _exec(action: GuiActionSpec) -> GuiActionOutcome:
        executed.append(action)
        return GuiActionOutcome(ok=True)

    async def _minor_shift_ocr() -> str:
        return "Invoice Dashboard - Create Invoice Form"

    player = MacroPlayer()
    ok_res = await player.play(
        macro,
        execute=_exec,
        read_ocr=_minor_shift_ocr,
        variables={"customer": "Globex"},
    )
    assert ok_res.completed is True
    assert ok_res.fallback_to_model is False
    assert executed[1].text == "Globex"

    async def _drifted_ocr() -> str:
        return "Unexpected Error Modal 500"

    drift_res = await player.play(
        macro,
        execute=_exec,
        read_ocr=_drifted_ocr,
        variables={"customer": "Globex"},
    )
    assert drift_res.completed is False
    assert drift_res.fallback_to_model is True
