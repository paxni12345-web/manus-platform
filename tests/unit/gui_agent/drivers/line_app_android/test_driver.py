"""Unit tests for `LineAppAndroidDriver`."""

from __future__ import annotations

from packages.gui_agent.drivers.line_app_android.driver import LineAppAndroidDriver
from packages.gui_agent.types import ActionKind


def test_line_app_android_driver_actions() -> None:
    drv = LineAppAndroidDriver()
    assert drv.app_id == "line_app_android"
    launch = drv.build_launch_action()
    assert launch.kind == ActionKind.open_app
    steps = drv.build_step_actions("btn_ok", "ทดสอบ")
    assert [a.kind for a in steps] == [ActionKind.click, ActionKind.type]
