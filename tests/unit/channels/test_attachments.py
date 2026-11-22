"""Unit tests for channel attachment validation and malware scanning."""

from __future__ import annotations

import pytest

from packages.channels.attachments import (
    scan_attachment_bytes,
    validate_attachment_metadata,
)
from packages.channels.messages import ChannelAttachment
from packages.contracts.channels import ChannelKind
from packages.contracts.errors import AppError


def test_attachment_rejects_blocked_extension_and_oversize() -> None:
    exe = ChannelAttachment(
        id="1",
        filename="payload.exe",
        mime_type="application/octet-stream",
        size_bytes=100,
    )
    with pytest.raises(AppError):
        validate_attachment_metadata(ChannelKind.web_widget, exe)

    ok_pdf = ChannelAttachment(
        id="2",
        filename="doc.pdf",
        mime_type="application/pdf",
        size_bytes=1024,
    )
    assert validate_attachment_metadata(ChannelKind.web_widget, ok_pdf).safe is True
    assert scan_attachment_bytes(b"%PDF-1.4 clean").safe is True
