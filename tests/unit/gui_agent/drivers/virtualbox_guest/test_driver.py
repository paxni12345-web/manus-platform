"""Unit tests for `VirtualboxGuestDriver`."""

from __future__ import annotations

from packages.gui_agent.drivers.virtualbox_guest.driver import VirtualboxGuestDriver
from packages.gui_agent.types import ActionKind


def test_virtualbox_guest_driver_actions() -> None:
    drv = VirtualboxGuestDriver()
    assert drv.app_id == "virtualbox_guest"
    launch = drv.build_launch_action()
    assert launch.kind == ActionKind.open_app
    steps = drv.build_step_actions("btn_ok", "ทดสอบ")
    assert [a.kind for a in steps] == [ActionKind.click, ActionKind.type]
