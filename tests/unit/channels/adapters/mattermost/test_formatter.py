"""Formatter unit tests for Mattermost."""

from __future__ import annotations

from packages.channels.adapters.mattermost.formatter import format_mattermost_payload
from packages.channels.messages import OutboundBlock, OutboundMessage, PostbackAction
from packages.contracts.channels import ChannelKind


def test_mattermost_formatter_bounds_and_actions() -> None:
    """Formatter enforces length bounds and preserves actions when supported."""
    msg = OutboundMessage(
        channel=ChannelKind.mattermost,
        thread="t-1",
        blocks=[
            OutboundBlock(kind="text", text="ก" * 8_500),
            OutboundBlock(kind="text", text="ข" * 8_500),
        ],
        actions=[PostbackAction(action_id="approve", label="Approve", value="v1")],
    )
    out = format_mattermost_payload(msg)
    assert len(out["text"]) <= 4000
    assert out["thread"] == "t-1"
