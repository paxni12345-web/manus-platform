"""Unit tests for `InkscapeDriver`."""

from __future__ import annotations

from packages.gui_agent.drivers.inkscape.driver import InkscapeDriver
from packages.gui_agent.types import ActionKind


def test_inkscape_driver_actions() -> None:
    drv = InkscapeDriver()
    assert drv.app_id == "inkscape"
    launch = drv.build_launch_action()
    assert launch.kind == ActionKind.open_app
    steps = drv.build_step_actions("btn_ok", "ทดสอบ")
    assert [a.kind for a in steps] == [ActionKind.click, ActionKind.type]
