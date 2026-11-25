"""Per-channel capability matrix for formatting, buttons, files, threads, and limits.

Callers: Adapter classes, formatters, streaming_updates, and outbound pipeline.
Constraints: Covers all 25 ChannelKind members; <= 120 LOC.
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


_MB = 1024 * 1024

# (buttons, files, threads, edit, markdown, max_text, max_actions, max_mb)
_CAP_SPECS: dict[ChannelKind, tuple[bool, bool, bool, bool, bool, int, int, int]] = {
    ChannelKind.web_widget: (True, True, True, True, True, 8000, 8, 25),
    ChannelKind.line_oa: (True, True, False, False, False, 5000, 4, 10),
    ChannelKind.telegram: (True, True, True, True, True, 4096, 8, 20),
    ChannelKind.discord: (True, True, True, True, True, 2000, 5, 25),
    ChannelKind.whatsapp: (True, True, False, False, True, 4096, 3, 16),
    ChannelKind.facebook_messenger: (True, True, False, False, False, 2000, 11, 25),
    ChannelKind.instagram_dm: (True, True, False, False, False, 1000, 5, 8),
    ChannelKind.slack: (True, True, True, True, True, 4000, 10, 50),
    ChannelKind.microsoft_teams: (True, True, True, True, True, 4000, 6, 25),
    ChannelKind.google_chat: (True, True, True, True, True, 4096, 6, 25),
    ChannelKind.wechat_official: (True, True, False, False, False, 2048, 3, 10),
    ChannelKind.kakaotalk: (True, True, False, False, False, 1000, 5, 10),
    ChannelKind.viber: (True, True, False, False, False, 7000, 6, 24),
    ChannelKind.zalo: (True, True, False, False, False, 2000, 4, 5),
    ChannelKind.sms_twilio: (False, False, False, False, False, 1600, 0, 1),
    ChannelKind.email_inbound: (False, True, True, False, True, 16000, 0, 25),
    ChannelKind.matrix: (True, True, True, True, True, 8000, 6, 50),
    ChannelKind.mattermost: (True, True, True, True, True, 4000, 8, 50),
    ChannelKind.rocket_chat: (True, True, True, True, True, 4000, 6, 25),
    ChannelKind.zulip: (False, True, True, True, True, 4000, 0, 25),
    ChannelKind.twitch_chat: (False, False, False, False, False, 500, 0, 1),
    ChannelKind.webex: (True, True, True, True, True, 4000, 6, 25),
    ChannelKind.intercom_inbox: (True, True, True, False, True, 4000, 5, 25),
    ChannelKind.zendesk_messaging: (True, True, True, False, True, 4000, 5, 25),
    ChannelKind.band: (False, True, True, False, False, 2000, 0, 10),
}

CHANNEL_CAPABILITIES: dict[ChannelKind, ChannelCapabilities] = {
    ch: ChannelCapabilities(
        channel=ch,
        supports_buttons=vals[0],
        supports_files=vals[1],
        supports_threads=vals[2],
        supports_edit_message=vals[3],
        supports_markdown=vals[4],
        max_text_length=vals[5],
        max_actions=vals[6],
        max_file_bytes=vals[7] * _MB,
    )
    for ch, vals in _CAP_SPECS.items()
}


def get_capabilities(channel: ChannelKind) -> ChannelCapabilities:
    """Return declared capabilities for `channel`."""
    return CHANNEL_CAPABILITIES[channel]


__all__ = [
    "CHANNEL_CAPABILITIES",
    "ChannelCapabilities",
    "get_capabilities",
]
