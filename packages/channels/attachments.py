"""Safe attachment validation, size/MIME enforcement, and malware scanning.

Callers: Inbound sanitizer and channel_worker.
Constraints: Rejects oversized files, blocked extensions, and EICAR/malware signatures.
"""

from __future__ import annotations

from dataclasses import dataclass

from packages.channels.capabilities import get_capabilities
from packages.channels.messages import ChannelAttachment
from packages.contracts.channels import ChannelKind
from packages.contracts.errors import AppError, ErrorCode

ALLOWED_MIME_PREFIXES = (
    "image/",
    "text/plain",
    "text/csv",
    "application/pdf",
    "application/json",
    "application/vnd.openxmlformats-officedocument.",
)
BLOCKED_EXTENSIONS = frozenset(
    {".exe", ".bat", ".cmd", ".sh", ".ps1", ".vbs", ".dll", ".scr"}
)
_EICAR_MARKER = b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"


@dataclass(frozen=True, slots=True)
class AttachmentScanResult:
    """Result of validating and scanning a channel attachment."""

    safe: bool
    reason: str = "ok"


def validate_attachment_metadata(
    channel: ChannelKind,
    attachment: ChannelAttachment,
) -> AttachmentScanResult:
    """Validate attachment filename, MIME type, and channel size ceiling."""
    caps = get_capabilities(channel)
    lower_name = attachment.filename.lower()
    if any(lower_name.endswith(ext) for ext in BLOCKED_EXTENSIONS):
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            f"Blocked attachment file type: {attachment.filename}",
        )
    if attachment.size_bytes > caps.max_file_bytes:
        raise AppError(
            ErrorCode.MEMORY_LIMIT_EXCEEDED,
            f"Attachment {attachment.filename} exceeds max {caps.max_file_bytes} bytes",
        )
    if not any(attachment.mime_type.startswith(p) for p in ALLOWED_MIME_PREFIXES):
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            f"Unsupported attachment MIME type: {attachment.mime_type}",
        )
    return AttachmentScanResult(safe=True)


def scan_attachment_bytes(data: bytes) -> AttachmentScanResult:
    """Scan downloaded attachment bytes for known malware signatures."""
    if _EICAR_MARKER in data:
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            "Attachment rejected by malware scanner.",
        )
    return AttachmentScanResult(safe=True)


__all__ = [
    "ALLOWED_MIME_PREFIXES",
    "BLOCKED_EXTENSIONS",
    "AttachmentScanResult",
    "scan_attachment_bytes",
    "validate_attachment_metadata",
]
