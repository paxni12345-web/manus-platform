"""Unit tests for `ObsStudioDriver`."""

from __future__ import annotations

from packages.gui_agent.drivers.obs_studio.driver import ObsStudioDriver
from packages.gui_agent.types import ActionKind


def test_obs_studio_driver_actions() -> None:
    drv = ObsStudioDriver()
    assert drv.app_id == "obs_studio"
    launch = drv.build_launch_action()
    assert launch.kind == ActionKind.open_app
    steps = drv.build_step_actions("btn_ok", "ทดสอบ")
    assert [a.kind for a in steps] == [ActionKind.click, ActionKind.type]
