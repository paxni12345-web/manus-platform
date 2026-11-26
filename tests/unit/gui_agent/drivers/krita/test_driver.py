"""Unit tests for `KritaDriver`."""

from __future__ import annotations

from packages.gui_agent.drivers.krita.driver import KritaDriver
from packages.gui_agent.types import ActionKind


def test_krita_driver_actions() -> None:
    drv = KritaDriver()
    assert drv.app_id == "krita"
    launch = drv.build_launch_action()
    assert launch.kind == ActionKind.open_app
    steps = drv.build_step_actions("btn_ok", "ทดสอบ")
    assert [a.kind for a in steps] == [ActionKind.click, ActionKind.type]
