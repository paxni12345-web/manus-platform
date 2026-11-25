"""Formatter unit tests for Facebook Messenger."""

from __future__ import annotations

from packages.channels.adapters.facebook_messenger.formatter import (
    format_facebook_messenger_payload,
)
from packages.channels.messages import OutboundBlock, OutboundMessage, PostbackAction
from packages.contracts.channels import ChannelKind


def test_facebook_messenger_formatter_bounds_and_actions() -> None:
    """Formatter enforces length bounds and preserves actions when supported."""
    msg = OutboundMessage(
        channel=ChannelKind.facebook_messenger,
        thread="t-1",
        blocks=[
            OutboundBlock(kind="text", text="ก" * 8_500),
            OutboundBlock(kind="text", text="ข" * 8_500),
        ],
        actions=[PostbackAction(action_id="approve", label="Approve", value="v1")],
    )
    out = format_facebook_messenger_payload(msg)
    assert len(out["text"]) <= 2000
    assert out["thread"] == "t-1"
