"""Signature unit tests for Discord Interactions (Ed25519)."""

from __future__ import annotations

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from packages.channels.adapters.discord.signature import verify_discord_signature
from packages.channels.base import WebhookRequest
from packages.contracts.channels import ChannelKind


def test_discord_ed25519_signature_and_replay_check() -> None:
    priv = Ed25519PrivateKey.generate()
    pub_hex = priv.public_key().public_bytes_raw().hex()
    ts = "1700000000"
    body = b'{"id":"1","type":2}'
    sig_hex = priv.sign(ts.encode("utf-8") + body).hex()

    req = WebhookRequest(
        channel=ChannelKind.discord,
        headers={
            "X-Signature-Ed25519": sig_hex,
            "X-Signature-Timestamp": ts,
        },
        body=body,
        received_at_ts=1700000010.0,
    )
    assert verify_discord_signature(req, secret=pub_hex) is True

    tampered = WebhookRequest(
        channel=ChannelKind.discord,
        headers=req.headers,
        body=b'{"id":"2","type":2}',
        received_at_ts=1700000010.0,
    )
    assert verify_discord_signature(tampered, secret=pub_hex) is False

    stale = WebhookRequest(
        channel=ChannelKind.discord,
        headers=req.headers,
        body=body,
        received_at_ts=1700001000.0,
    )
    assert verify_discord_signature(stale, secret=pub_hex) is False
