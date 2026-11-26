"""Unit tests for `LibreofficeWriterDriver`."""

from __future__ import annotations

from packages.gui_agent.drivers.libreoffice_writer.driver import LibreofficeWriterDriver
from packages.gui_agent.types import ActionKind


def test_libreoffice_writer_driver_actions() -> None:
    drv = LibreofficeWriterDriver()
    assert drv.app_id == "libreoffice_writer"
    launch = drv.build_launch_action()
    assert launch.kind == ActionKind.open_app
    steps = drv.build_step_actions("btn_ok", "ทดสอบ")
    assert [a.kind for a in steps] == [ActionKind.click, ActionKind.type]
