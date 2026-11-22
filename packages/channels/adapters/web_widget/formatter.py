"""Web Chat Widget outbound message formatter."""

from __future__ import annotations

from typing import Any

from packages.channels.capabilities import get_capabilities
from packages.channels.messages import OutboundMessage
from packages.contracts.channels import ChannelKind


def format_widget_payload(message: OutboundMessage) -> dict[str, Any]:
    """Format OutboundMessage into Web Chat Widget JSON frame."""
    caps = get_capabilities(ChannelKind.web_widget)
    return {
        "thread": message.thread,
        "blocks": [
            {"kind": b.kind, "text": b.text[: caps.max_text_length]}
            for b in message.blocks
        ],
        "actions": [
            {"id": a.action_id, "label": a.label, "value": a.value}
            for a in message.actions[: caps.max_actions]
        ],
        "reply_to": message.reply_to,
    }


__all__ = ["format_widget_payload"]
