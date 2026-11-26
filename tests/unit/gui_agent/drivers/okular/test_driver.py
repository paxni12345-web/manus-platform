"""Unit tests for `OkularDriver`."""

from __future__ import annotations

from packages.gui_agent.drivers.okular.driver import OkularDriver
from packages.gui_agent.types import ActionKind


def test_okular_driver_actions() -> None:
    drv = OkularDriver()
    assert drv.app_id == "okular"
    launch = drv.build_launch_action()
    assert launch.kind == ActionKind.open_app
    steps = drv.build_step_actions("btn_ok", "ทดสอบ")
    assert [a.kind for a in steps] == [ActionKind.click, ActionKind.type]
