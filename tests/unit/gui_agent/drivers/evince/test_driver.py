"""Unit tests for `EvinceDriver`."""

from __future__ import annotations

from packages.gui_agent.drivers.evince.driver import EvinceDriver
from packages.gui_agent.types import ActionKind


def test_evince_driver_actions() -> None:
    drv = EvinceDriver()
    assert drv.app_id == "evince"
    launch = drv.build_launch_action()
    assert launch.kind == ActionKind.open_app
    steps = drv.build_step_actions("btn_ok", "ทดสอบ")
    assert [a.kind for a in steps] == [ActionKind.click, ActionKind.type]
