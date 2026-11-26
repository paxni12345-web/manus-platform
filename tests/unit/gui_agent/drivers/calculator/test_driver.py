"""Unit tests for `CalculatorDriver`."""

from __future__ import annotations

from packages.gui_agent.drivers.calculator.driver import CalculatorDriver
from packages.gui_agent.types import ActionKind


def test_calculator_driver_actions() -> None:
    drv = CalculatorDriver()
    assert drv.app_id == "calculator"
    launch = drv.build_launch_action()
    assert launch.kind == ActionKind.open_app
    steps = drv.build_step_actions("btn_ok", "ทดสอบ")
    assert [a.kind for a in steps] == [ActionKind.click, ActionKind.type]
