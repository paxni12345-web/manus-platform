"""Unit tests for `packages.gui_agent.types`."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from packages.gui_agent.types import (
    A11yNode,
    Action,
    ActionKind,
    ActionResult,
    BoundingBox,
    Observation,
    OcrBlock,
    Point,
    WindowInfo,
)


def test_types_round_trip() -> None:
    obs = Observation(
        screenshot=b"\x89PNG\r\n\x1a\n\x00\x00",
        width=1280,
        height=720,
        a11y_tree=(
            A11yNode(
                ref="n1",
                role="button",
                name="Submit",
                bounds=BoundingBox(x=10, y=20, width=100, height=40),
            ),
        ),
        ocr_blocks=(
            OcrBlock(
                text="Submit",
                bounds=BoundingBox(x=10, y=20, width=100, height=40),
                confidence=0.98,
            ),
        ),
        cursor=Point(x=50, y=40),
        window_list=(WindowInfo(window_id="w1", title="Editor", focused=True),),
    )
    restored = Observation.model_validate_json(obs.model_dump_json())
    assert restored.screenshot == obs.screenshot
    assert restored.a11y_tree is not None
    assert restored.a11y_tree[0].ref == "n1"

    action = Action(kind=ActionKind.click, x=120, y=240, target_ref="n1")
    spec = action.to_contract()
    assert Action.from_contract(spec) == action

    result = ActionResult(ok=True, post_observation=obs)
    assert result.ok is True


def test_out_of_bounds_coordinates_raise_validation_error() -> None:
    with pytest.raises(ValidationError):
        Action(kind=ActionKind.click, x=-1, y=10)
    with pytest.raises(ValidationError):
        Action(kind=ActionKind.click, x=7681, y=10)
    with pytest.raises(ValidationError):
        Action(kind=ActionKind.drag, x=10, y=10, to_x=10, to_y=4321)
    with pytest.raises(ValidationError):
        Point(x=0, y=-5)
