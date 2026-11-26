"""Unit tests for `TextEditorDriver`."""

from __future__ import annotations

from packages.gui_agent.drivers.text_editor.driver import TextEditorDriver
from packages.gui_agent.types import ActionKind


def test_text_editor_driver_actions() -> None:
    drv = TextEditorDriver()
    assert drv.app_id == "text_editor"
    launch = drv.build_launch_action()
    assert launch.kind == ActionKind.open_app
    steps = drv.build_step_actions("btn_ok", "ทดสอบ")
    assert [a.kind for a in steps] == [ActionKind.click, ActionKind.type]
