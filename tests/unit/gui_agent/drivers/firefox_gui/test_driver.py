"""Unit tests for `FirefoxGuiDriver`."""

from __future__ import annotations

from packages.gui_agent.drivers.firefox_gui.driver import FirefoxGuiDriver
from packages.gui_agent.types import ActionKind


def test_firefox_gui_driver_actions() -> None:
    drv = FirefoxGuiDriver()
    assert drv.app_id == "firefox_gui"
    launch = drv.build_launch_action()
    assert launch.kind == ActionKind.open_app
    steps = drv.build_step_actions("btn_ok", "ทดสอบ")
    assert [a.kind for a in steps] == [ActionKind.click, ActionKind.type]
