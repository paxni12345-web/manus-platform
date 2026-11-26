"""Unit tests for `ShotcutDriver`."""

from __future__ import annotations

from packages.gui_agent.drivers.shotcut.driver import ShotcutDriver
from packages.gui_agent.types import ActionKind


def test_shotcut_driver_actions() -> None:
    drv = ShotcutDriver()
    assert drv.app_id == "shotcut"
    launch = drv.build_launch_action()
    assert launch.kind == ActionKind.open_app
    steps = drv.build_step_actions("btn_ok", "ทดสอบ")
    assert [a.kind for a in steps] == [ActionKind.click, ActionKind.type]
