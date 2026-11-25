"""Signature unit tests for Twitch Chat."""

from __future__ import annotations

import hashlib
import hmac

from packages.channels.adapters.twitch_chat.signature import (
    verify_twitch_chat_signature,
)
from packages.channels.base import WebhookRequest
from packages.contracts.channels import ChannelKind


def test_twitch_chat_signature_valid_invalid_and_replay() -> None:
    """Valid HMAC passes; bad secret or stale timestamp fails."""
    body = b'{"ok": true}'
    secret = "twitch_chat-sec"
    sig = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    req = WebhookRequest(
        channel=ChannelKind.twitch_chat,
        headers={
            "twitch-eventsub-message-signature": sig,
            "x-webhook-timestamp": "1000",
        },
        body=body,
        received_at_ts=1005.0,
    )
    assert verify_twitch_chat_signature(req, secret=secret) is True
    assert verify_twitch_chat_signature(req, secret="wrong") is False

    stale = WebhookRequest(
        channel=ChannelKind.twitch_chat,
        headers={
            "twitch-eventsub-message-signature": sig,
            "x-webhook-timestamp": "100",
        },
        body=body,
        received_at_ts=1005.0,
    )
    assert verify_twitch_chat_signature(stale, secret=secret) is False
