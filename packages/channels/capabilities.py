"""Per-channel capability matrix for formatting, buttons, files, threads, and limits.

Callers: Adapter classes, formatters, streaming_updates, and outbound pipeline.
Constraints: Covers all ChannelKind members.
"""

from __future__ import annotations

from dataclasses import dataclass

from packages.contracts.channels import ChannelKind


@dataclass(frozen=True, slots=True)
class ChannelCapabilities:
    """Declares what UI/messaging features a channel supports."""

    channel: ChannelKind
    supports_buttons: bool
    supports_files: bool
    supports_threads: bool
    supports_edit_message: bool
    supports_markdown: bool
    max_text_length: int
    max_actions: int
    max_file_bytes: int


CHANNEL_CAPABILITIES: dict[ChannelKind, ChannelCapabilities] = {
    ChannelKind.web_widget: ChannelCapabilities(
        channel=ChannelKind.web_widget,
        supports_buttons=True,
        supports_files=True,
        supports_threads=True,
        supports_edit_message=True,
        supports_markdown=True,
        max_text_length=8000,
        max_actions=8,
        max_file_bytes=25 * 1024 * 1024,
    ),
    ChannelKind.line_oa: ChannelCapabilities(
        channel=ChannelKind.line_oa,
        supports_buttons=True,
        supports_files=True,
        supports_threads=False,
        supports_edit_message=False,
        supports_markdown=False,
        max_text_length=5000,
        max_actions=4,
        max_file_bytes=10 * 1024 * 1024,
    ),
    ChannelKind.telegram: ChannelCapabilities(
        channel=ChannelKind.telegram,
        supports_buttons=True,
        supports_files=True,
        supports_threads=True,
        supports_edit_message=True,
        supports_markdown=True,
        max_text_length=4096,
        max_actions=8,
        max_file_bytes=20 * 1024 * 1024,
    ),
    ChannelKind.discord: ChannelCapabilities(
        channel=ChannelKind.discord,
        supports_buttons=True,
        supports_files=True,
        supports_threads=True,
        supports_edit_message=True,
        supports_markdown=True,
        max_text_length=2000,
        max_actions=5,
        max_file_bytes=25 * 1024 * 1024,
    ),
}


def get_capabilities(channel: ChannelKind) -> ChannelCapabilities:
    """Return declared capabilities for `channel`."""
    return CHANNEL_CAPABILITIES[channel]


__all__ = [
    "CHANNEL_CAPABILITIES",
    "ChannelCapabilities",
    "get_capabilities",
]
