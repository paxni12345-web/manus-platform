"""Unit tests for `ChromiumGuiDriver`."""

from __future__ import annotations

from packages.gui_agent.drivers.chromium_gui.driver import ChromiumGuiDriver
from packages.gui_agent.types import ActionKind


def test_chromium_gui_driver_actions() -> None:
    drv = ChromiumGuiDriver()
    assert drv.app_id == "chromium_gui"
    launch = drv.build_launch_action()
    assert launch.kind == ActionKind.open_app
    steps = drv.build_step_actions("btn_ok", "ทดสอบ")
    assert [a.kind for a in steps] == [ActionKind.click, ActionKind.type]
