"""Security test: exported GUI screenshots mask password, OTP, and card fields."""

from __future__ import annotations

import pytest

from packages.gui_agent.perception.masking import SensitiveRegionMasker
from packages.gui_agent.types import A11yNode, BoundingBox, OcrBlock


@pytest.mark.security
def test_gui_screen_masking_redacts_password_and_card_regions() -> None:
    """Sensitive a11y nodes and OCR card blocks are zero-masked before export."""
    raw_image = bytes([0xAA] * 1000)
    a11y_tree = (
        A11yNode(
            ref="node-1",
            role="textbox",
            name="Password",
            sensitive=True,
            bounds=BoundingBox(x=100, y=100, width=200, height=40),
        ),
    )
    ocr_blocks = (
        OcrBlock(
            text="4111-1111-1111-1234",
            bounds=BoundingBox(x=100, y=200, width=220, height=30),
        ),
    )

    masker = SensitiveRegionMasker()
    result = masker.mask(
        raw_image,
        width=1280,
        height=720,
        a11y_tree=a11y_tree,
        ocr_blocks=ocr_blocks,
    )
    assert result.redaction_count == 2
    assert len(result.regions) == 2
    assert result.masked_bytes != raw_image
    assert b"\x00" in result.masked_bytes


@pytest.mark.security
def test_gui_screen_masking_leaves_non_sensitive_screen_untouched() -> None:
    """Screens without sensitive fields are returned unmodified."""
    raw_image = bytes([0x55] * 256)
    a11y_tree = (
        A11yNode(
            ref="node-2",
            role="button",
            name="Submit Report",
            sensitive=False,
            bounds=BoundingBox(x=10, y=10, width=80, height=30),
        ),
    )
    masker = SensitiveRegionMasker()
    result = masker.mask(raw_image, width=800, height=600, a11y_tree=a11y_tree)
    assert result.redaction_count == 0
    assert result.masked_bytes == raw_image
