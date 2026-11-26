"""Unit tests for `packages.gui_agent.action_space`."""

from __future__ import annotations

import pytest

from packages.contracts.gui import GuiEnvKind
from packages.gui_agent.action_space import ActionSpace
from packages.gui_agent.types import Action, ActionKind


def test_action_space_differs_by_environment() -> None:
    desktop = ActionSpace(env_kind=GuiEnvKind.linux_desktop)
    android = ActionSpace(env_kind=GuiEnvKind.android)

    assert desktop.is_allowed(ActionKind.right_click)
    assert not android.is_allowed(ActionKind.right_click)

    with pytest.raises(ValueError, match="not allowed"):
        android.validate_action(Action(kind=ActionKind.right_click, x=10, y=10))

    desktop_enum = desktop.to_tool_schema()["input_schema"]["properties"]["kind"][
        "enum"
    ]
    android_enum = android.to_tool_schema()["input_schema"]["properties"]["kind"][
        "enum"
    ]
    assert "right_click" in desktop_enum
    assert "right_click" not in android_enum
