"""Unit tests for `packages.gui_agent.actions.app_launch`."""

from __future__ import annotations

import pytest

from packages.gui_agent.actions.app_launch import AppLaunchController
from packages.gui_agent.types import ActionKind


def test_app_launch_enforces_allowlist() -> None:
    ctrl = AppLaunchController(allowlist={"libreoffice_writer", "firefox"})
    act = ctrl.build_launch_action("libreoffice_writer")
    assert act.kind == ActionKind.open_app
    assert act.target_ref == "libreoffice_writer"

    with pytest.raises(ValueError, match="not in the GUI allowlist"):
        ctrl.build_launch_action("rm_rf_tool")
