"""Discord Interactions outbound message formatter."""

from __future__ import annotations

from typing import Any

from packages.channels.capabilities import get_capabilities
from packages.channels.messages import OutboundMessage
from packages.contracts.channels import ChannelKind


def format_discord_payload(message: OutboundMessage) -> dict[str, Any]:
    """Format OutboundMessage into Discord webhook/interaction response JSON."""
    caps = get_capabilities(ChannelKind.discord)
    content = message.plain_text()[: caps.max_text_length] or "..."
    payload: dict[str, Any] = {"content": content}
    if message.actions:
        payload["components"] = [
            {
                "type": 1,
                "components": [
                    {
                        "type": 2,
                        "style": 1,
                        "label": act.label[:80],
                        "custom_id": f"{act.action_id}:{act.value}"[:100],
                    }
                    for act in message.actions[: caps.max_actions]
                ],
            }
        ]
    return payload


__all__ = ["format_discord_payload"]
