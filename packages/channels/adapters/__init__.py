"""Channel adapters package exporting the four Ext2 adapters."""

from __future__ import annotations

from packages.channels.adapters.discord.adapter import DiscordAdapter
from packages.channels.adapters.line_oa.adapter import LineOaAdapter
from packages.channels.adapters.telegram.adapter import TelegramAdapter
from packages.channels.adapters.web_widget.adapter import WebWidgetAdapter

__all__ = [
    "DiscordAdapter",
    "LineOaAdapter",
    "TelegramAdapter",
    "WebWidgetAdapter",
]
