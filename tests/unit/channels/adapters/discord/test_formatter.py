"""Formatter unit tests for Discord Interactions."""

from __future__ import annotations

from packages.channels.adapters.discord.formatter import format_discord_payload
from packages.channels.messages import OutboundBlock, OutboundMessage, PostbackAction
from packages.contracts.channels import ChannelKind


def test_discord_formatter_components() -> None:
    msg = OutboundMessage(
        channel=ChannelKind.discord,
        thread="chan_1",
        blocks=[OutboundBlock(kind="text", text="Confirm action?")],
        actions=[PostbackAction(action_id="approve", label="Approve", value="tok")],
    )
    payload = format_discord_payload(msg)
    assert payload["content"] == "Confirm action?"
    assert payload["components"][0]["components"][0]["custom_id"] == "approve:tok"
