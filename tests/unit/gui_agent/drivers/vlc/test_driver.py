"""Unit tests for `VlcDriver`."""

from __future__ import annotations

from packages.gui_agent.drivers.vlc.driver import VlcDriver
from packages.gui_agent.types import ActionKind


def test_vlc_driver_actions() -> None:
    drv = VlcDriver()
    assert drv.app_id == "vlc"
    launch = drv.build_launch_action()
    assert launch.kind == ActionKind.open_app
    steps = drv.build_step_actions("btn_ok", "ทดสอบ")
    assert [a.kind for a in steps] == [ActionKind.click, ActionKind.type]
