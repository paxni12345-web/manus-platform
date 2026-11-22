"""Adapter unit tests for Telegram Bot."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.channels.adapters.telegram.adapter import TelegramAdapter
from packages.channels.base import WebhookRequest
from packages.channels.messages import OutboundBlock, OutboundMessage
from packages.contracts.channels import ChannelKind

_FIXTURE = (
    Path(__file__).resolve().parents[5]
    / "packages/channels/adapters/telegram/fixtures/payloads.json"
)


@pytest.mark.asyncio
async def test_telegram_adapter_verify_parse_and_send() -> None:
    adapter = TelegramAdapter()
    body = _FIXTURE.read_bytes()
    req = WebhookRequest(
        channel=ChannelKind.telegram,
        headers={"X-Telegram-Bot-Api-Secret-Token": "tg_sec"},
        body=body,
    )
    assert adapter.verify(req, secret="tg_sec") is True
    msgs = adapter.parse(req)
    assert len(msgs) == 1
    assert msgs[0].text == "Check status of my last run"
    assert msgs[0].external_user == "11223344"

    res = await adapter.send(
        OutboundMessage(
            channel=ChannelKind.telegram,
            thread="11223344",
            blocks=[OutboundBlock(kind="text", text="All good")],
        )
    )
    assert res.ok is True
