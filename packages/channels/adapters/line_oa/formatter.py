"""LINE Official Account outbound message formatter."""

from __future__ import annotations

from typing import Any

from packages.channels.capabilities import get_capabilities
from packages.channels.messages import OutboundMessage
from packages.contracts.channels import ChannelKind


def format_line_messages(message: OutboundMessage) -> list[dict[str, Any]]:
    """Format OutboundMessage into LINE Messaging API message objects."""
    caps = get_capabilities(ChannelKind.line_oa)
    text = message.plain_text()[: caps.max_text_length] or "..."
    msg_obj: dict[str, Any] = {"type": "text", "text": text}
    if message.actions:
        msg_obj["quickReply"] = {
            "items": [
                {
                    "type": "action",
                    "action": {
                        "type": "postback",
                        "label": act.label[:20],
                        "data": f"{act.action_id}:{act.value}",
                    },
                }
                for act in message.actions[: caps.max_actions]
            ]
        }
    return [msg_obj]


__all__ = ["format_line_messages"]
