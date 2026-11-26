"""Unit tests for `packages.gui_agent.grounding.native_computer_use`."""

from __future__ import annotations

import pytest

from packages.gui_agent.grounding.native_computer_use import (
    NativeComputerUseMapper,
)
from packages.gui_agent.types import ActionKind


def test_native_computer_use_maps_all_actions_and_rejects_unknown() -> None:
    mapper = NativeComputerUseMapper()
    assert (
        mapper.to_action({"action": "left_click", "coordinate": [10, 20]}).kind
        == ActionKind.click
    )
    assert (
        mapper.to_action({"action": "double_click", "x": 1, "y": 2}).kind
        == ActionKind.double_click
    )
    assert (
        mapper.to_action({"action": "right_click", "x": 1, "y": 2}).kind
        == ActionKind.right_click
    )
    assert mapper.to_action({"action": "type", "text": "hello"}).kind == ActionKind.type
    assert mapper.to_action({"action": "key", "key": "Return"}).keys == ("Return",)
    assert (
        mapper.to_action({"action": "scroll", "direction": "down", "amount": 3}).kind
        == ActionKind.scroll
    )
    drag = mapper.to_action(
        {
            "action": "left_click_drag",
            "start_coordinate": [10, 10],
            "end_coordinate": [50, 50],
        }
    )
    assert drag.kind == ActionKind.drag
    assert (drag.to_x, drag.to_y) == (50, 50)
    assert mapper.to_action({"action": "wait", "amount": 500}).kind == ActionKind.wait
    assert mapper.to_action({"action": "screenshot"}).kind == ActionKind.screenshot
    assert (
        mapper.to_action({"action": "open_app", "target_ref": "calc"}).kind
        == ActionKind.open_app
    )
    assert mapper.to_action({"action": "done"}).kind == ActionKind.done

    with pytest.raises(ValueError, match="Unsupported"):
        mapper.to_action({"action": "self_destruct"})
