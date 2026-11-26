"""Unit tests for `TerminalGuiDriver`."""

from __future__ import annotations

from packages.gui_agent.drivers.terminal_gui.driver import TerminalGuiDriver
from packages.gui_agent.types import ActionKind


def test_terminal_gui_driver_actions() -> None:
    drv = TerminalGuiDriver()
    assert drv.app_id == "terminal_gui"
    launch = drv.build_launch_action()
    assert launch.kind == ActionKind.open_app
    steps = drv.build_step_actions("btn_ok", "ทดสอบ")
    assert [a.kind for a in steps] == [ActionKind.click, ActionKind.type]
