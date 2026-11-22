"""Unit tests for inbound sanitization and malware/oversize attachment rejection."""

from __future__ import annotations

import pytest

from packages.channels.inbound import sanitize_inbound_message
from packages.channels.messages import ChannelAttachment, InboundMessage
from packages.contracts.channels import ChannelKind
from packages.contracts.errors import AppError


def test_inbound_rejects_oversize_and_malware_attachments() -> None:
    oversize = InboundMessage(
        event_id="e1",
        channel=ChannelKind.line_oa,
        external_user="U1",
        thread="U1",
        text="check file",
        attachments=[
            ChannelAttachment(
                id="a1",
                filename="huge.pdf",
                mime_type="application/pdf",
                size_bytes=50 * 1024 * 1024,
            )
        ],
    )
    with pytest.raises(AppError):
        sanitize_inbound_message(oversize)

    eicar_msg = InboundMessage(
        event_id="e2",
        channel=ChannelKind.line_oa,
        external_user="U1",
        thread="U1",
        text="hello\x00world",
        attachments=[
            ChannelAttachment(
                id="a2",
                filename="note.txt",
                mime_type="text/plain",
                size_bytes=68,
            )
        ],
    )
    with pytest.raises(AppError):
        eicar = b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"
        sanitize_inbound_message(
            eicar_msg,
            attachment_bytes_by_id={"a2": eicar},
        )
