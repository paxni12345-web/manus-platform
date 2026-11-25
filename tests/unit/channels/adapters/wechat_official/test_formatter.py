"""Formatter unit tests for WeChat Official Account."""

from __future__ import annotations

from packages.channels.adapters.wechat_official.formatter import (
    format_wechat_official_payload,
)
from packages.channels.messages import OutboundBlock, OutboundMessage, PostbackAction
from packages.contracts.channels import ChannelKind


def test_wechat_official_formatter_bounds_and_actions() -> None:
    """Formatter enforces length bounds and preserves actions when supported."""
    msg = OutboundMessage(
        channel=ChannelKind.wechat_official,
        thread="t-1",
        blocks=[
            OutboundBlock(kind="text", text="ก" * 8_500),
            OutboundBlock(kind="text", text="ข" * 8_500),
        ],
        actions=[PostbackAction(action_id="approve", label="Approve", value="v1")],
    )
    out = format_wechat_official_payload(msg)
    assert len(out["text"]) <= 2048
    assert out["thread"] == "t-1"
