"""Signature unit tests for Viber Bot."""

from __future__ import annotations

import hashlib
import hmac

from packages.channels.adapters.viber.signature import verify_viber_signature
from packages.channels.base import WebhookRequest
from packages.contracts.channels import ChannelKind


def test_viber_signature_valid_invalid_and_replay() -> None:
    """Valid HMAC passes; bad secret or stale timestamp fails."""
    body = b'{"ok": true}'
    secret = "viber-sec"
    sig = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    req = WebhookRequest(
        channel=ChannelKind.viber,
        headers={"x-viber-content-signature": sig, "x-webhook-timestamp": "1000"},
        body=body,
        received_at_ts=1005.0,
    )
    assert verify_viber_signature(req, secret=secret) is True
    assert verify_viber_signature(req, secret="wrong") is False

    stale = WebhookRequest(
        channel=ChannelKind.viber,
        headers={"x-viber-content-signature": sig, "x-webhook-timestamp": "100"},
        body=body,
        received_at_ts=1005.0,
    )
    assert verify_viber_signature(stale, secret=secret) is False
