"""Unit tests for `packages.gui_agent.grounding.base`."""

from __future__ import annotations

from packages.gui_agent.grounding.base import Grounder, Target
from packages.gui_agent.types import BoundingBox, Observation


class _DummyGrounder:
    async def locate(self, instruction: str, observation: Observation) -> list[Target]:
        return [
            Target(
                ref="btn_1",
                x=60,
                y=40,
                bounds=BoundingBox(x=20, y=20, width=80, height=40),
                confidence=0.95,
            )
        ]


async def test_grounder_returns_ref_coords_and_confidence() -> None:
    grounder: Grounder = _DummyGrounder()
    obs = Observation(screenshot=b"img")
    targets = await grounder.locate("Submit", obs)
    assert len(targets) == 1
    assert targets[0].ref == "btn_1"
    assert (targets[0].x, targets[0].y) == (60, 40)
    assert targets[0].confidence == 0.95
