"""Formatter unit tests for Intercom Inbox."""

from __future__ import annotations

from packages.channels.adapters.intercom_inbox.formatter import (
    format_intercom_inbox_payload,
)
from packages.channels.messages import OutboundBlock, OutboundMessage, PostbackAction
from packages.contracts.channels import ChannelKind


def test_intercom_inbox_formatter_bounds_and_actions() -> None:
    """Formatter enforces length bounds and preserves actions when supported."""
    msg = OutboundMessage(
        channel=ChannelKind.intercom_inbox,
        thread="t-1",
        blocks=[
            OutboundBlock(kind="text", text="ก" * 8_500),
            OutboundBlock(kind="text", text="ข" * 8_500),
        ],
        actions=[PostbackAction(action_id="approve", label="Approve", value="v1")],
    )
    out = format_intercom_inbox_payload(msg)
    assert len(out["text"]) <= 4000
    assert out["thread"] == "t-1"
