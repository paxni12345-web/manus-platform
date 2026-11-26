"""Unit tests for `AndroidFilesDriver`."""

from __future__ import annotations

from packages.gui_agent.drivers.android_files.driver import AndroidFilesDriver
from packages.gui_agent.types import ActionKind


def test_android_files_driver_actions() -> None:
    drv = AndroidFilesDriver()
    assert drv.app_id == "android_files"
    launch = drv.build_launch_action()
    assert launch.kind == ActionKind.open_app
    steps = drv.build_step_actions("btn_ok", "ทดสอบ")
    assert [a.kind for a in steps] == [ActionKind.click, ActionKind.type]
