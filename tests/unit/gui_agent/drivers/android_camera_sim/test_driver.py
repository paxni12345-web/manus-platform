"""Unit tests for `AndroidCameraSimDriver`."""

from __future__ import annotations

from packages.gui_agent.drivers.android_camera_sim.driver import AndroidCameraSimDriver
from packages.gui_agent.types import ActionKind


def test_android_camera_sim_driver_actions() -> None:
    drv = AndroidCameraSimDriver()
    assert drv.app_id == "android_camera_sim"
    launch = drv.build_launch_action()
    assert launch.kind == ActionKind.open_app
    steps = drv.build_step_actions("btn_ok", "ทดสอบ")
    assert [a.kind for a in steps] == [ActionKind.click, ActionKind.type]
