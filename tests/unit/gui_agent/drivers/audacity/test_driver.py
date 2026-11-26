"""Unit tests for `AudacityDriver`."""

from __future__ import annotations

from packages.gui_agent.drivers.audacity.driver import AudacityDriver
from packages.gui_agent.types import ActionKind


def test_audacity_driver_actions() -> None:
    drv = AudacityDriver()
    assert drv.app_id == "audacity"
    launch = drv.build_launch_action()
    assert launch.kind == ActionKind.open_app
    steps = drv.build_step_actions("btn_ok", "ทดสอบ")
    assert [a.kind for a in steps] == [ActionKind.click, ActionKind.type]
