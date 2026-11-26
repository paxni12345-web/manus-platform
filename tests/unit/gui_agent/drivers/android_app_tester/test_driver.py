"""Unit tests for `AndroidAppTesterDriver`."""

from __future__ import annotations

from packages.gui_agent.drivers.android_app_tester.driver import AndroidAppTesterDriver
from packages.gui_agent.types import ActionKind


def test_android_app_tester_driver_actions() -> None:
    drv = AndroidAppTesterDriver()
    assert drv.app_id == "android_app_tester"
    launch = drv.build_launch_action()
    assert launch.kind == ActionKind.open_app
    steps = drv.build_step_actions("btn_ok", "ทดสอบ")
    assert [a.kind for a in steps] == [ActionKind.click, ActionKind.type]
