"""Unit tests for `packages.gui_agent.perception.ocr`."""

from __future__ import annotations

from packages.gui_agent.perception.ocr import ThaiEnglishOcrReader
from packages.gui_agent.types import BoundingBox, OcrBlock


class _FakeOcrEngine:
    async def recognize(
        self, image_bytes: bytes, languages: tuple[str, ...]
    ) -> list[OcrBlock]:
        assert "th" in languages
        return [
            OcrBlock(
                text="บันทึกข้อมูล",
                bounds=BoundingBox(x=100, y=200, width=120, height=36),
                confidence=0.94,
                lang="th",
            ),
            OcrBlock(
                text="noise",
                bounds=BoundingBox(x=1, y=1, width=5, height=5),
                confidence=0.2,
                lang="en",
            ),
        ]


async def test_ocr_reads_thai_button_and_filters_low_confidence() -> None:
    reader = ThaiEnglishOcrReader(min_confidence=0.5)
    blocks = await reader.read(_FakeOcrEngine(), b"fake-image")
    assert len(blocks) == 1
    assert blocks[0].text == "บันทึกข้อมูล"
    assert blocks[0].lang == "th"
