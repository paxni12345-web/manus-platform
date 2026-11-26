"""Thai and English OCR reader for GUI screenshots."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from packages.gui_agent.types import OcrBlock


@runtime_checkable
class OcrEngine(Protocol):
    """Protocol for OCR engines supporting Thai and English text extraction."""

    async def recognize(
        self, image_bytes: bytes, languages: tuple[str, ...]
    ) -> list[OcrBlock]:
        """Extract text blocks with bounding boxes from `image_bytes`."""


class ThaiEnglishOcrReader:
    """Extracts Thai and English `OcrBlock` items above a confidence threshold."""

    def __init__(
        self,
        languages: tuple[str, ...] = ("th", "en"),
        min_confidence: float = 0.5,
    ) -> None:
        self.languages = languages
        self.min_confidence = min_confidence

    async def read(self, engine: OcrEngine, image_bytes: bytes) -> tuple[OcrBlock, ...]:
        """Run OCR and filter blocks by `min_confidence` and non-empty text."""
        if not image_bytes:
            return ()
        blocks = await engine.recognize(image_bytes, self.languages)
        return tuple(
            block
            for block in blocks
            if block.text.strip() and block.confidence >= self.min_confidence
        )


__all__ = ["OcrEngine", "ThaiEnglishOcrReader"]
