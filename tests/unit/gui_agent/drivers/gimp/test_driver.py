"""Unit tests for `GimpDriver`."""

from __future__ import annotations

from packages.gui_agent.drivers.gimp.driver import GimpDriver
from packages.gui_agent.types import ActionKind


def test_gimp_driver_actions() -> None:
    drv = GimpDriver()
    assert drv.app_id == "gimp"
    launch = drv.build_launch_action()
    assert launch.kind == ActionKind.open_app
    steps = drv.build_step_actions("btn_ok", "ทดสอบ")
    assert [a.kind for a in steps] == [ActionKind.click, ActionKind.type]
