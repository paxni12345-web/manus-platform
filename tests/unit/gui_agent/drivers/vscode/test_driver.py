"""Unit tests for `VscodeDriver`."""

from __future__ import annotations

from packages.gui_agent.drivers.vscode.driver import VscodeDriver
from packages.gui_agent.types import ActionKind


def test_vscode_driver_actions() -> None:
    drv = VscodeDriver()
    assert drv.app_id == "vscode"
    launch = drv.build_launch_action()
    assert launch.kind == ActionKind.open_app
    steps = drv.build_step_actions("btn_ok", "ทดสอบ")
    assert [a.kind for a in steps] == [ActionKind.click, ActionKind.type]
