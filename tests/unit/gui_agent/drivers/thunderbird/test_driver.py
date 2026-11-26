"""Unit tests for `ThunderbirdDriver`."""

from __future__ import annotations

from packages.gui_agent.drivers.thunderbird.driver import ThunderbirdDriver
from packages.gui_agent.types import ActionKind


def test_thunderbird_driver_actions() -> None:
    drv = ThunderbirdDriver()
    assert drv.app_id == "thunderbird"
    launch = drv.build_launch_action()
    assert launch.kind == ActionKind.open_app
    steps = drv.build_step_actions("btn_ok", "ทดสอบ")
    assert [a.kind for a in steps] == [ActionKind.click, ActionKind.type]
