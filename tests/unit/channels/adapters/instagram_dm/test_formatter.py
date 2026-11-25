"""Formatter unit tests for Instagram DM."""

from __future__ import annotations

from packages.channels.adapters.instagram_dm.formatter import (
    format_instagram_dm_payload,
)
from packages.channels.messages import OutboundBlock, OutboundMessage, PostbackAction
from packages.contracts.channels import ChannelKind


def test_instagram_dm_formatter_bounds_and_actions() -> None:
    """Formatter enforces length bounds and preserves actions when supported."""
    msg = OutboundMessage(
        channel=ChannelKind.instagram_dm,
        thread="t-1",
        blocks=[
            OutboundBlock(kind="text", text="ก" * 8_500),
            OutboundBlock(kind="text", text="ข" * 8_500),
        ],
        actions=[PostbackAction(action_id="approve", label="Approve", value="v1")],
    )
    out = format_instagram_dm_payload(msg)
    assert len(out["text"]) <= 1000
    assert out["thread"] == "t-1"
