"""Unit tests for `BlenderBasicDriver`."""

from __future__ import annotations

from packages.gui_agent.drivers.blender_basic.driver import BlenderBasicDriver
from packages.gui_agent.types import ActionKind


def test_blender_basic_driver_actions() -> None:
    drv = BlenderBasicDriver()
    assert drv.app_id == "blender_basic"
    launch = drv.build_launch_action()
    assert launch.kind == ActionKind.open_app
    steps = drv.build_step_actions("btn_ok", "ทดสอบ")
    assert [a.kind for a in steps] == [ActionKind.click, ActionKind.type]
