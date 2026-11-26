"""Unit tests for `LegacyWindowsAppDriver`."""

from __future__ import annotations

from packages.gui_agent.drivers.legacy_windows_app.driver import LegacyWindowsAppDriver
from packages.gui_agent.types import ActionKind


def test_legacy_windows_app_driver_actions() -> None:
    drv = LegacyWindowsAppDriver()
    assert drv.app_id == "legacy_windows_app"
    launch = drv.build_launch_action()
    assert launch.kind == ActionKind.open_app
    steps = drv.build_step_actions("btn_ok", "ทดสอบ")
    assert [a.kind for a in steps] == [ActionKind.click, ActionKind.type]
