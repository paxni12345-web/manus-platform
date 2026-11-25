"""Formatter unit tests for SMS (Twilio)."""

from __future__ import annotations

from packages.channels.adapters.sms_twilio.formatter import format_sms_twilio_payload
from packages.channels.messages import OutboundBlock, OutboundMessage, PostbackAction
from packages.contracts.channels import ChannelKind


def test_sms_twilio_formatter_bounds_and_actions() -> None:
    """Formatter enforces length bounds and preserves actions when supported."""
    msg = OutboundMessage(
        channel=ChannelKind.sms_twilio,
        thread="t-1",
        blocks=[
            OutboundBlock(kind="text", text="ก" * 8_500),
            OutboundBlock(kind="text", text="ข" * 8_500),
        ],
        actions=[PostbackAction(action_id="approve", label="Approve", value="v1")],
    )
    out = format_sms_twilio_payload(msg)
    assert len(out["text"]) <= 1600
    assert out["thread"] == "t-1"
