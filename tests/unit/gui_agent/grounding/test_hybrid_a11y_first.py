"""Unit tests for `packages.gui_agent.grounding.hybrid_a11y_first`."""

from __future__ import annotations

from packages.gui_agent.grounding.base import Target
from packages.gui_agent.grounding.hybrid_a11y_first import HybridA11yFirstGrounder
from packages.gui_agent.types import A11yNode, BoundingBox, Observation, OcrBlock


class _SpyVlmGrounder:
    def __init__(self) -> None:
        self.called = False

    async def locate(self, instruction: str, observation: Observation) -> list[Target]:
        self.called = True
        return [Target(ref="vlm_0", x=300, y=300, confidence=0.8, source="vlm")]


async def test_hybrid_skips_vlm_when_a11y_matches() -> None:
    spy = _SpyVlmGrounder()
    grounder = HybridA11yFirstGrounder(vlm_grounder=spy)
    obs = Observation(
        screenshot=b"img",
        a11y_tree=(
            A11yNode(
                ref="el_1",
                role="button",
                name="Save",
                bounds=BoundingBox(x=10, y=20, width=80, height=30),
            ),
        ),
    )
    hits = await grounder.locate("Save", obs)
    assert len(hits) == 1
    assert hits[0].source == "a11y"
    assert spy.called is False


async def test_hybrid_falls_back_to_ocr_then_vlm() -> None:
    spy_ocr = _SpyVlmGrounder()
    grounder_ocr = HybridA11yFirstGrounder(vlm_grounder=spy_ocr)
    obs_ocr = Observation(
        screenshot=b"img",
        ocr_blocks=(
            OcrBlock(
                text="Submit",
                bounds=BoundingBox(x=100, y=100, width=60, height=20),
                confidence=0.9,
            ),
        ),
    )
    ocr_hits = await grounder_ocr.locate("Submit", obs_ocr)
    assert ocr_hits[0].source == "ocr"
    assert spy_ocr.called is False

    spy_vlm = _SpyVlmGrounder()
    grounder_vlm = HybridA11yFirstGrounder(vlm_grounder=spy_vlm)
    vlm_hits = await grounder_vlm.locate("Missing", Observation(screenshot=b"img"))
    assert spy_vlm.called is True
    assert vlm_hits[0].source == "vlm"
