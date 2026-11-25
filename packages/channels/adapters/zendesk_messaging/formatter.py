"""Zendesk Messaging outbound message formatter."""

from __future__ import annotations

from typing import Any

from packages.channels.capabilities import get_capabilities
from packages.channels.messages import OutboundMessage
from packages.contracts.channels import ChannelKind


def format_zendesk_messaging_payload(message: OutboundMessage) -> dict[str, Any]:
    """Format OutboundMessage payload respecting channel length caps."""
    caps = get_capabilities(ChannelKind.zendesk_messaging)
    raw = message.plain_text() or "..."
    limit = min(4000, caps.max_text_length)
    text = raw[:limit]
    payload: dict[str, Any] = {
        "channel": "zendesk_messaging",
        "thread": message.thread,
        "text": text,
    }
    if message.actions and caps.supports_buttons:
        payload["actions"] = [
            {"id": a.action_id, "label": a.label, "value": a.value}
            for a in message.actions[: caps.max_actions]
        ]
    return payload


__all__ = ["format_zendesk_messaging_payload"]
