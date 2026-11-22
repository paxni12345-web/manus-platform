"""Telegram Bot outbound message formatter."""

from __future__ import annotations

from typing import Any

from packages.channels.capabilities import get_capabilities
from packages.channels.messages import OutboundMessage
from packages.contracts.channels import ChannelKind


def format_telegram_payload(message: OutboundMessage) -> dict[str, Any]:
    """Format OutboundMessage into Telegram sendMessage payload."""
    caps = get_capabilities(ChannelKind.telegram)
    text = message.plain_text()[: caps.max_text_length] or "..."
    payload: dict[str, Any] = {
        "chat_id": message.thread,
        "text": text,
        "parse_mode": "Markdown",
    }
    if message.actions:
        payload["reply_markup"] = {
            "inline_keyboard": [
                [
                    {
                        "text": act.label,
                        "callback_data": f"{act.action_id}:{act.value}"[:64],
                    }
                    for act in message.actions[: caps.max_actions]
                ]
            ]
        }
    return payload


__all__ = ["format_telegram_payload"]
