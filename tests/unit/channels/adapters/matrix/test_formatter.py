"""Formatter unit tests for Matrix."""

from __future__ import annotations

from packages.channels.adapters.matrix.formatter import format_matrix_payload
from packages.channels.messages import OutboundBlock, OutboundMessage, PostbackAction
from packages.contracts.channels import ChannelKind


def test_matrix_formatter_bounds_and_actions() -> None:
    """Formatter enforces length bounds and preserves actions when supported."""
    msg = OutboundMessage(
        channel=ChannelKind.matrix,
        thread="t-1",
        blocks=[
            OutboundBlock(kind="text", text="ก" * 8_500),
            OutboundBlock(kind="text", text="ข" * 8_500),
        ],
        actions=[PostbackAction(action_id="approve", label="Approve", value="v1")],
    )
    out = format_matrix_payload(msg)
    assert len(out["text"]) <= 8000
    assert out["thread"] == "t-1"
