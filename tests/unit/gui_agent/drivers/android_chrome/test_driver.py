"""Unit tests for `AndroidChromeDriver`."""

from __future__ import annotations

from packages.gui_agent.drivers.android_chrome.driver import AndroidChromeDriver
from packages.gui_agent.types import ActionKind


def test_android_chrome_driver_actions() -> None:
    drv = AndroidChromeDriver()
    assert drv.app_id == "android_chrome"
    launch = drv.build_launch_action()
    assert launch.kind == ActionKind.open_app
    steps = drv.build_step_actions("btn_ok", "ทดสอบ")
    assert [a.kind for a in steps] == [ActionKind.click, ActionKind.type]
