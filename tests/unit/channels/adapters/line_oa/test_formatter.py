"""Formatter unit tests for LINE Official Account."""

from __future__ import annotations

from packages.channels.adapters.line_oa.formatter import format_line_messages
from packages.channels.messages import OutboundBlock, OutboundMessage, PostbackAction
from packages.contracts.channels import ChannelKind


def test_line_formatter_formats_text_and_quick_reply() -> None:
    msg = OutboundMessage(
        channel=ChannelKind.line_oa,
        thread="U1",
        blocks=[OutboundBlock(kind="text", text="Approve deployment?")],
        actions=[PostbackAction(action_id="approve", label="Approve", value="tok1")],
    )
    out = format_line_messages(msg)
    assert len(out) == 1
    assert out[0]["text"] == "Approve deployment?"
    assert out[0]["quickReply"]["items"][0]["action"]["data"] == "approve:tok1"
