"""Unit tests for `KdenliveDriver`."""

from __future__ import annotations

from packages.gui_agent.drivers.kdenlive.driver import KdenliveDriver
from packages.gui_agent.types import ActionKind


def test_kdenlive_driver_actions() -> None:
    drv = KdenliveDriver()
    assert drv.app_id == "kdenlive"
    launch = drv.build_launch_action()
    assert launch.kind == ActionKind.open_app
    steps = drv.build_step_actions("btn_ok", "ทดสอบ")
    assert [a.kind for a in steps] == [ActionKind.click, ActionKind.type]
