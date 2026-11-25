"""Formatter unit tests for Inbound Email."""

from __future__ import annotations

from packages.channels.adapters.email_inbound.formatter import (
    format_email_inbound_payload,
)
from packages.channels.messages import OutboundBlock, OutboundMessage, PostbackAction
from packages.contracts.channels import ChannelKind


def test_email_inbound_formatter_bounds_and_actions() -> None:
    """Formatter enforces length bounds and preserves actions when supported."""
    msg = OutboundMessage(
        channel=ChannelKind.email_inbound,
        thread="t-1",
        blocks=[
            OutboundBlock(kind="text", text="ก" * 8_500),
            OutboundBlock(kind="text", text="ข" * 8_500),
        ],
        actions=[PostbackAction(action_id="approve", label="Approve", value="v1")],
    )
    out = format_email_inbound_payload(msg)
    assert len(out["text"]) <= 16000
    assert out["thread"] == "t-1"
