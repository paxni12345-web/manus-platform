"""Unit tests for `packages.gui_agent.perception.masking`."""

from __future__ import annotations

from packages.gui_agent.perception.masking import SensitiveRegionMasker
from packages.gui_agent.types import A11yNode, BoundingBox


def test_masking_redacts_password_field_in_exported_image() -> None:
    masker = SensitiveRegionMasker()
    nodes = (
        A11yNode(
            ref="pw1",
            role="password_text",
            name="รหัสผ่าน",
            bounds=BoundingBox(x=100, y=100, width=200, height=40),
            sensitive=True,
        ),
    )
    raw = b"\xff" * 4000
    result = masker.mask(raw, width=1280, height=720, a11y_tree=nodes)
    assert result.redaction_count == 1
    assert result.masked_bytes != raw
    assert b"\x00" in result.masked_bytes
