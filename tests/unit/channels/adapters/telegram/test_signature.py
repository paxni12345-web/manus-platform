"""Signature unit tests for Telegram Bot."""

from __future__ import annotations

from packages.channels.adapters.telegram.signature import verify_telegram_signature
from packages.channels.base import WebhookRequest
from packages.contracts.channels import ChannelKind


def test_telegram_signature_valid_invalid_and_stale_timestamp() -> None:
    req = WebhookRequest(
        channel=ChannelKind.telegram,
        headers={
            "X-Telegram-Bot-Api-Secret-Token": "tg_secret",
            "X-Telegram-Timestamp": "1000",
        },
        body=b"{}",
        received_at_ts=1010.0,
    )
    assert verify_telegram_signature(req, secret="tg_secret") is True
    assert verify_telegram_signature(req, secret="bad") is False

    stale = WebhookRequest(
        channel=ChannelKind.telegram,
        headers={
            "X-Telegram-Bot-Api-Secret-Token": "tg_secret",
            "X-Telegram-Timestamp": "100",
        },
        body=b"{}",
        received_at_ts=1000.0,
    )
    assert verify_telegram_signature(stale, secret="tg_secret") is False
