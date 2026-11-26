"""Unit tests for `AndroidSettingsDriver`."""

from __future__ import annotations

from packages.gui_agent.drivers.android_settings.driver import AndroidSettingsDriver
from packages.gui_agent.types import ActionKind


def test_android_settings_driver_actions() -> None:
    drv = AndroidSettingsDriver()
    assert drv.app_id == "android_settings"
    launch = drv.build_launch_action()
    assert launch.kind == ActionKind.open_app
    steps = drv.build_step_actions("btn_ok", "ทดสอบ")
    assert [a.kind for a in steps] == [ActionKind.click, ActionKind.type]
