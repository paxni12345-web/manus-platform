"""Unit tests for `FileManagerDriver`."""

from __future__ import annotations

from packages.gui_agent.drivers.file_manager.driver import FileManagerDriver
from packages.gui_agent.types import ActionKind


def test_file_manager_driver_actions() -> None:
    drv = FileManagerDriver()
    assert drv.app_id == "file_manager"
    launch = drv.build_launch_action()
    assert launch.kind == ActionKind.open_app
    steps = drv.build_step_actions("btn_ok", "ทดสอบ")
    assert [a.kind for a in steps] == [ActionKind.click, ActionKind.type]
