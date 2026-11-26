"""Sensitive region masking for password fields, OTPs, and payment cards."""

from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict, Field

from packages.gui_agent.types import A11yNode, BoundingBox, OcrBlock

_SENSITIVE_NAME_RE = re.compile(
    r"(password|passcode|pin|otp|cvv|cvc|credit.?card|รหัสผ่าน|เลขบัตร)",
    re.IGNORECASE,
)
_CARD_NUMBER_RE = re.compile(r"\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b")


class SensitiveRegion(BaseModel):
    """A detected sensitive screen region that must be masked before export."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    bounds: BoundingBox
    reason: str = Field(min_length=1, max_length=64)


class MaskingResult(BaseModel):
    """Result of masking sensitive regions on an exported screenshot."""

    model_config = ConfigDict(
        extra="forbid",
        ser_json_bytes="base64",
        val_json_bytes="base64",
    )

    masked_bytes: bytes
    regions: tuple[SensitiveRegion, ...] = ()
    redaction_count: int = Field(default=0, ge=0)


class SensitiveRegionMasker:
    """Detects and redacts sensitive UI regions from exported screenshots."""

    def detect_regions(
        self,
        a11y_tree: tuple[A11yNode, ...] | None = None,
        ocr_blocks: tuple[OcrBlock, ...] | None = None,
    ) -> tuple[SensitiveRegion, ...]:
        """Collect bounding boxes for password, OTP, and card regions."""
        regions: list[SensitiveRegion] = []

        def _walk(nodes: tuple[A11yNode, ...]) -> None:
            for node in nodes:
                is_sensitive = node.sensitive or bool(
                    _SENSITIVE_NAME_RE.search(f"{node.role} {node.name}")
                )
                if is_sensitive and node.bounds is not None:
                    regions.append(
                        SensitiveRegion(bounds=node.bounds, reason="a11y_sensitive")
                    )
                if node.children:
                    _walk(node.children)

        if a11y_tree:
            _walk(a11y_tree)

        if ocr_blocks:
            for block in ocr_blocks:
                if _CARD_NUMBER_RE.search(block.text) or _SENSITIVE_NAME_RE.search(
                    block.text
                ):
                    regions.append(
                        SensitiveRegion(bounds=block.bounds, reason="ocr_sensitive")
                    )
        return tuple(regions)

    def mask(
        self,
        image_bytes: bytes,
        width: int,
        height: int,
        a11y_tree: tuple[A11yNode, ...] | None = None,
        ocr_blocks: tuple[OcrBlock, ...] | None = None,
    ) -> MaskingResult:
        """Mask sensitive regions in `image_bytes` using deterministic redaction."""
        regions = self.detect_regions(a11y_tree=a11y_tree, ocr_blocks=ocr_blocks)
        if not regions or not image_bytes:
            return MaskingResult(
                masked_bytes=image_bytes,
                regions=regions,
                redaction_count=len(regions),
            )
        buf = bytearray(image_bytes)
        total = len(buf)
        area = max(1, width * height)
        for region in regions:
            start_ratio = (region.bounds.y * width + region.bounds.x) / area
            end_ratio = (region.bounds.bottom * width + region.bounds.right) / area
            start_idx = max(0, min(total - 1, int(start_ratio * total)))
            end_idx = max(start_idx + 1, min(total, int(end_ratio * total) + 1))
            for idx in range(start_idx, end_idx):
                buf[idx] = 0
        return MaskingResult(
            masked_bytes=bytes(buf),
            regions=regions,
            redaction_count=len(regions),
        )


__all__ = ["MaskingResult", "SensitiveRegion", "SensitiveRegionMasker"]
