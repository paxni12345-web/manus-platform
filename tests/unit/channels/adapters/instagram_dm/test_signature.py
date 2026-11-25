"""Signature unit tests for Instagram DM."""

from __future__ import annotations

import hashlib
import hmac

from packages.channels.adapters.instagram_dm.signature import (
    verify_instagram_dm_signature,
)
from packages.channels.base import WebhookRequest
from packages.contracts.channels import ChannelKind


def test_instagram_dm_signature_valid_invalid_and_replay() -> None:
    """Valid HMAC passes; bad secret or stale timestamp fails."""
    body = b'{"ok": true}'
    secret = "instagram_dm-sec"
    sig = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    req = WebhookRequest(
        channel=ChannelKind.instagram_dm,
        headers={"x-hub-signature-256": sig, "x-webhook-timestamp": "1000"},
        body=body,
        received_at_ts=1005.0,
    )
    assert verify_instagram_dm_signature(req, secret=secret) is True
    assert verify_instagram_dm_signature(req, secret="wrong") is False

    stale = WebhookRequest(
        channel=ChannelKind.instagram_dm,
        headers={"x-hub-signature-256": sig, "x-webhook-timestamp": "100"},
        body=body,
        received_at_ts=1005.0,
    )
    assert verify_instagram_dm_signature(stale, secret=secret) is False
