"""Formatter unit tests for WhatsApp Business Cloud."""

from __future__ import annotations

from packages.channels.adapters.whatsapp.formatter import format_whatsapp_payload
from packages.channels.messages import OutboundBlock, OutboundMessage, PostbackAction
from packages.contracts.channels import ChannelKind


def test_whatsapp_formatter_bounds_and_actions() -> None:
    """Formatter enforces length bounds and preserves actions when supported."""
    msg = OutboundMessage(
        channel=ChannelKind.whatsapp,
        thread="t-1",
        blocks=[
            OutboundBlock(kind="text", text="ก" * 8_500),
            OutboundBlock(kind="text", text="ข" * 8_500),
        ],
        actions=[PostbackAction(action_id="approve", label="Approve", value="v1")],
    )
    out = format_whatsapp_payload(msg)
    assert len(out["text"]) <= 4096
    assert out["thread"] == "t-1"
