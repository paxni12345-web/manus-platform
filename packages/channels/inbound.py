"""Inbound message sanitization and untrusted-content wrapping.

Callers: Gateway before dispatching to task/worker.
Constraints: Strips control chars, validates attachments, cleans external text.
"""

from __future__ import annotations

import re

from packages.channels.attachments import (
    scan_attachment_bytes,
    validate_attachment_metadata,
)
from packages.channels.messages import InboundMessage

_CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def sanitize_text(text: str, *, max_length: int = 16000) -> str:
    """Strip unsafe ASCII control characters and enforce length ceiling."""
    cleaned = _CONTROL_CHAR_RE.sub("", text).strip()
    if len(cleaned) > max_length:
        return cleaned[:max_length]
    return cleaned


def sanitize_inbound_message(
    message: InboundMessage,
    *,
    attachment_bytes_by_id: dict[str, bytes] | None = None,
) -> InboundMessage:
    """Sanitize text and validate/scan all attachments on an InboundMessage."""
    for att in message.attachments:
        validate_attachment_metadata(message.channel, att)
        if attachment_bytes_by_id and att.id in attachment_bytes_by_id:
            scan_attachment_bytes(attachment_bytes_by_id[att.id])

    cleaned_text = sanitize_text(message.text)
    return message.model_copy(update={"text": cleaned_text})


__all__ = ["sanitize_inbound_message", "sanitize_text"]
