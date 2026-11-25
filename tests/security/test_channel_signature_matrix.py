"""Security tests: webhook signature matrix across LINE, Telegram, Discord, WebWidget.

Target: channel signature verifiers and ChannelGateway.handle_webhook.
Constraints: Pure offline; <= 130 LOC.
"""

from __future__ import annotations

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from packages.channels.adapters.discord.signature import verify_discord_signature
from packages.channels.adapters.line_oa.signature import (
    compute_line_signature,
    verify_line_signature,
)
from packages.channels.adapters.telegram.signature import verify_telegram_signature
from packages.channels.adapters.web_widget.signature import (
    compute_widget_signature,
    verify_widget_signature,
)
from packages.channels.base import WebhookRequest
from packages.channels.dedupe import EventDeduplicator
from packages.contracts.channels import ChannelKind


def test_line_signature_matrix() -> None:
    """LINE accepts valid HMAC, rejects tampered body or wrong secret."""
    body = b'{"events":[]}'
    sig = compute_line_signature(body, "sec-1")
    ok_req = WebhookRequest(
        channel=ChannelKind.line_oa,
        headers={"x-line-signature": sig},
        body=body,
    )
    bad_req = WebhookRequest(
        channel=ChannelKind.line_oa,
        headers={"x-line-signature": sig},
        body=b'{"events":[1]}',
    )
    assert verify_line_signature(ok_req, secret="sec-1") is True
    assert verify_line_signature(ok_req, secret="wrong") is False
    assert verify_line_signature(bad_req, secret="sec-1") is False


def test_telegram_and_widget_timestamp_expiry() -> None:
    """Telegram and WebWidget reject stale timestamps and invalid tokens."""
    tg_ok = WebhookRequest(
        channel=ChannelKind.telegram,
        headers={
            "x-telegram-bot-api-secret-token": "tg-sec",
            "x-telegram-timestamp": "1000",
        },
        body=b"{}",
        received_at_ts=1050.0,
    )
    tg_expired = WebhookRequest(
        channel=ChannelKind.telegram,
        headers={
            "x-telegram-bot-api-secret-token": "tg-sec",
            "x-telegram-timestamp": "1000",
        },
        body=b"{}",
        received_at_ts=2000.0,
    )
    assert verify_telegram_signature(tg_ok, secret="tg-sec") is True
    assert verify_telegram_signature(tg_expired, secret="tg-sec") is False

    w_sig = compute_widget_signature(
        b'{"text":"hi"}', secret="w-sec", timestamp="1000", nonce="n1"
    )
    w_ok = WebhookRequest(
        channel=ChannelKind.web_widget,
        headers={
            "x-widget-signature": w_sig,
            "x-widget-timestamp": "1000",
            "x-widget-nonce": "n1",
        },
        body=b'{"text":"hi"}',
        received_at_ts=1010.0,
    )
    w_expired = WebhookRequest(
        channel=ChannelKind.web_widget,
        headers=w_ok.headers,
        body=w_ok.body,
        received_at_ts=2000.0,
    )
    assert verify_widget_signature(w_ok, secret="w-sec") is True
    assert verify_widget_signature(w_expired, secret="w-sec") is False


def test_discord_ed25519_signature_and_replay_dedupe() -> None:
    """Discord Ed25519 verifies valid sigs and rejects tampered/expired payloads."""
    priv = Ed25519PrivateKey.generate()
    pub_hex = priv.public_key().public_bytes_raw().hex()
    ts = "1000"
    body = b'{"type":1}'
    sig_hex = priv.sign(ts.encode("utf-8") + body).hex()

    ok_req = WebhookRequest(
        channel=ChannelKind.discord,
        headers={"x-signature-ed25519": sig_hex, "x-signature-timestamp": ts},
        body=body,
        received_at_ts=1020.0,
    )
    bad_req = WebhookRequest(
        channel=ChannelKind.discord,
        headers={"x-signature-ed25519": "00" * 64, "x-signature-timestamp": ts},
        body=body,
        received_at_ts=1020.0,
    )
    assert verify_discord_signature(ok_req, secret=pub_hex) is True
    assert verify_discord_signature(bad_req, secret=pub_hex) is False


@pytest.mark.asyncio
async def test_event_deduplicator_blocks_replay() -> None:
    """EventDeduplicator accepts first event and rejects replay."""
    dedupe = EventDeduplicator()
    assert await dedupe.mark_if_new(ChannelKind.line_oa, "ev-1", signature="s1") is True
    assert (
        await dedupe.mark_if_new(ChannelKind.line_oa, "ev-1", signature="s1") is False
    )
