"""Formatter unit tests for Telegram Bot."""

from __future__ import annotations

from packages.channels.adapters.telegram.formatter import format_telegram_payload
from packages.channels.messages import OutboundBlock, OutboundMessage, PostbackAction
from packages.contracts.channels import ChannelKind


def test_telegram_formatter_inline_keyboard() -> None:
    msg = OutboundMessage(
        channel=ChannelKind.telegram,
        thread="11223344",
        blocks=[OutboundBlock(kind="markdown", text="*Ready*")],
        actions=[PostbackAction(action_id="approve", label="Approve", value="t1")],
    )
    payload = format_telegram_payload(msg)
    assert payload["chat_id"] == "11223344"
    assert (
        payload["reply_markup"]["inline_keyboard"][0][0]["callback_data"]
        == "approve:t1"
    )
