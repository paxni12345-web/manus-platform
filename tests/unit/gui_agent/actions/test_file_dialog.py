"""Unit tests for `packages.gui_agent.actions.file_dialog`."""

from __future__ import annotations

import pytest

from packages.gui_agent.actions.file_dialog import FileDialogHelper
from packages.gui_agent.types import ActionKind


def test_file_dialog_allows_workspace_and_rejects_escape() -> None:
    helper = FileDialogHelper(workspace_root="/workspace")
    actions = helper.build_select_file_actions("/workspace/docs/report.pdf")
    assert actions[1].kind == ActionKind.type
    assert actions[1].text == "/workspace/docs/report.pdf"

    with pytest.raises(ValueError, match="outside"):
        helper.resolve_sandbox_path("/etc/passwd")

    with pytest.raises(ValueError, match="outside"):
        helper.resolve_sandbox_path("/workspace/../etc/passwd")
