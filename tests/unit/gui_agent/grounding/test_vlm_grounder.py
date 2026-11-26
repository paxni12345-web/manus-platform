"""Unit tests for `packages.gui_agent.grounding.vlm_grounder`."""

from __future__ import annotations

from typing import Any

from packages.gui_agent.coordinates import DisplayGeometry
from packages.gui_agent.grounding.vlm_grounder import VlmGrounder
from packages.gui_agent.types import Observation


class _FakeVisionRouter:
    async def locate_element(
        self,
        instruction: str,
        image_bytes: bytes,
        width: int,
        height: int,
        role: str = "vision",
    ) -> list[dict[str, Any]]:
        assert role == "vision"
        return [{"x": 640, "y": 360, "confidence": 0.91}]


async def test_vlm_grounder_transforms_model_coords_to_screen() -> None:
    geo = DisplayGeometry(
        screen_width=1920,
        screen_height=1080,
        model_width=1280,
        model_height=720,
    )
    grounder = VlmGrounder(router=_FakeVisionRouter(), geometry=geo)
    targets = await grounder.locate("center button", Observation(screenshot=b"img"))
    assert len(targets) == 1
    assert abs(targets[0].x - 960) <= 1
    assert abs(targets[0].y - 540) <= 1
