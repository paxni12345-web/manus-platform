"""Visual UI element detector for screens without accessibility metadata."""

from __future__ import annotations

from enum import StrEnum
from typing import Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

from packages.gui_agent.types import BoundingBox


class UiElementKind(StrEnum):
    """Visual UI element categories."""

    button = "button"
    input = "input"
    icon = "icon"
    checkbox = "checkbox"
    link = "link"
    text = "text"
    unknown = "unknown"


class DetectedUiElement(BaseModel):
    """Visually detected UI element with bounding box, kind, and confidence."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    element_id: str = Field(min_length=1, max_length=64)
    kind: UiElementKind
    bounds: BoundingBox
    confidence: float = Field(ge=0.0, le=1.0)
    label: str = Field(default="", max_length=256)


@runtime_checkable
class UiDetectorBackend(Protocol):
    """Protocol for visual UI element detection models."""

    async def detect(
        self, image_bytes: bytes, width: int, height: int
    ) -> list[DetectedUiElement]:
        """Detect interactive UI elements from `image_bytes`."""


class UiDetector:
    """Detects visual UI elements and filters by confidence threshold."""

    def __init__(self, min_confidence: float = 0.4) -> None:
        self.min_confidence = min_confidence

    async def detect(
        self,
        backend: UiDetectorBackend,
        image_bytes: bytes,
        width: int,
        height: int,
    ) -> tuple[DetectedUiElement, ...]:
        """Return detected UI elements sorted by descending confidence."""
        if not image_bytes:
            return ()
        raw = await backend.detect(image_bytes, width, height)
        filtered = [el for el in raw if el.confidence >= self.min_confidence]
        filtered.sort(key=lambda el: el.confidence, reverse=True)
        return tuple(filtered)


__all__ = [
    "DetectedUiElement",
    "UiDetector",
    "UiDetectorBackend",
    "UiElementKind",
]
