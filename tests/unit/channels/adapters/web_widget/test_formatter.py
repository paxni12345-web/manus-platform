"""Formatter unit tests for Web Chat Widget."""

from __future__ import annotations

from packages.channels.adapters.web_widget.formatter import format_widget_payload
from packages.channels.messages import OutboundBlock, OutboundMessage, PostbackAction
from packages.contracts.channels import ChannelKind


def test_web_widget_formatter() -> None:
    msg = OutboundMessage(
        channel=ChannelKind.web_widget,
        thread="sess_1",
        blocks=[OutboundBlock(kind="markdown", text="**Hello**")],
        actions=[PostbackAction(action_id="ok", label="OK", value="1")],
    )
    out = format_widget_payload(msg)
    assert out["thread"] == "sess_1"
    assert out["blocks"][0]["text"] == "**Hello**"
    assert out["actions"][0]["id"] == "ok"
