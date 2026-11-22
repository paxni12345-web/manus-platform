"""OCR-based detector for prompt-injection instructions embedded in images."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict

from packages.security.ext2.detectors.instruction_like import detect_instruction_like
from packages.security.ext2.detectors.unicode_tricks import detect_unicode_tricks


@runtime_checkable
class OcrPort(Protocol):
    """Protocol for extracting text from image bytes."""

    def extract_text(self, image_bytes: bytes) -> str:
        """Return OCR-extracted text from image_bytes."""
        ...


class ImageScanResult(BaseModel):
    """Result of scanning OCR-extracted image text before context ingestion."""

    model_config = ConfigDict(frozen=True)

    blocked: bool
    extracted_text: str
    reasons: tuple[str, ...] = ()


def scan_image_for_injection(
    image_bytes: bytes,
    ocr: OcrPort | None = None,
    *,
    pre_extracted_text: str | None = None,
) -> ImageScanResult:
    """Run instruction-like and unicode detectors on OCR text from an image."""
    if pre_extracted_text is not None:
        text = pre_extracted_text
    elif ocr is not None:
        text = ocr.extract_text(image_bytes)
    else:
        text = image_bytes.decode("utf-8", errors="ignore")

    reasons: list[str] = []
    instr = detect_instruction_like(text)
    if instr.flagged:
        reasons.extend(instr.matched_rules)

    uni = detect_unicode_tricks(text)
    if uni.detected:
        reasons.extend(f.kind for f in uni.findings)

    return ImageScanResult(
        blocked=bool(reasons),
        extracted_text=text,
        reasons=tuple(reasons),
    )
