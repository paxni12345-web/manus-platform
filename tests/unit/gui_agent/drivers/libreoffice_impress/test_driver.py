"""Unit tests for `LibreofficeImpressDriver`."""

from __future__ import annotations

from packages.gui_agent.drivers.libreoffice_impress.driver import (
    LibreofficeImpressDriver,
)
from packages.gui_agent.types import ActionKind


def test_libreoffice_impress_driver_actions() -> None:
    drv = LibreofficeImpressDriver()
    assert drv.app_id == "libreoffice_impress"
    launch = drv.build_launch_action()
    assert launch.kind == ActionKind.open_app
    steps = drv.build_step_actions("btn_ok", "ทดสอบ")
    assert [a.kind for a in steps] == [ActionKind.click, ActionKind.type]
