"""Unit tests for `packages.gui_agent.perception.ui_detector`."""

from __future__ import annotations

from packages.gui_agent.perception.ui_detector import (
    DetectedUiElement,
    UiDetector,
    UiElementKind,
)
from packages.gui_agent.types import BoundingBox


class _FakeDetectorBackend:
    async def detect(
        self, image_bytes: bytes, width: int, height: int
    ) -> list[DetectedUiElement]:
        return [
            DetectedUiElement(
                element_id="u1",
                kind=UiElementKind.button,
                bounds=BoundingBox(x=20, y=30, width=90, height=32),
                confidence=0.88,
                label="OK",
            ),
            DetectedUiElement(
                element_id="u2",
                kind=UiElementKind.icon,
                bounds=BoundingBox(x=5, y=5, width=16, height=16),
                confidence=0.15,
            ),
        ]


async def test_ui_detector_returns_bounds_kind_and_confidence() -> None:
    detector = UiDetector(min_confidence=0.4)
    elements = await detector.detect(_FakeDetectorBackend(), b"img", 1280, 720)
    assert len(elements) == 1
    assert elements[0].kind == UiElementKind.button
    assert elements[0].confidence == 0.88
    assert elements[0].bounds.width == 90
