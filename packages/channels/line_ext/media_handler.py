"""LINE media attachment validation and server-side content download prep."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, Literal

from packages.channels.capabilities import get_capabilities
from packages.contracts.channels import ChannelKind

MediaKind = Literal["image", "video", "audio", "file"]

LINE_DATA_CONTENT_BASE: Final[str] = "https://api-data.line.me/v2/bot/message"
_ALLOWED_MEDIA_KINDS: Final[frozenset[str]] = frozenset(
    {"image", "video", "audio", "file"}
)


@dataclass(frozen=True, slots=True)
class LineMediaAttachment:
    """Validated LINE media attachment metadata and download request descriptor."""

    message_id: str
    kind: MediaKind
    size_bytes: int
    download_url: str
    headers: dict[str, str]


def validate_outbound_media(kind: MediaKind, size_bytes: int) -> None:
    """Enforce LINE OA file size limits before sending or downloading media."""
    if kind not in _ALLOWED_MEDIA_KINDS:
        raise ValueError(f"Unsupported LINE media kind: {kind!r}")
    max_bytes = get_capabilities(ChannelKind.line_oa).max_file_bytes
    if size_bytes < 0 or size_bytes > max_bytes:
        raise ValueError(
            f"Media size {size_bytes} bytes exceeds LINE limit of {max_bytes} bytes"
        )


def prepare_media_download(
    message_id: str,
    kind: MediaKind,
    *,
    size_bytes: int,
    channel_access_token: str,
) -> LineMediaAttachment:
    """Prepare a server-side authenticated download descriptor for LINE media."""
    if not message_id.strip():
        raise ValueError("message_id must be non-empty")
    if not channel_access_token.strip():
        raise ValueError("channel_access_token is required")
    validate_outbound_media(kind, size_bytes)
    url = f"{LINE_DATA_CONTENT_BASE}/{message_id.strip()}/content"
    return LineMediaAttachment(
        message_id=message_id.strip(),
        kind=kind,
        size_bytes=size_bytes,
        download_url=url,
        headers={"Authorization": f"Bearer {channel_access_token}"},
    )


__all__ = [
    "LINE_DATA_CONTENT_BASE",
    "LineMediaAttachment",
    "MediaKind",
    "prepare_media_download",
    "validate_outbound_media",
]
