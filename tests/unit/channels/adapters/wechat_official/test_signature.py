"""Signature unit tests for WeChat Official Account."""

from __future__ import annotations

import hashlib
import hmac

from packages.channels.adapters.wechat_official.signature import (
    verify_wechat_official_signature,
)
from packages.channels.base import WebhookRequest
from packages.contracts.channels import ChannelKind


def test_wechat_official_signature_valid_invalid_and_replay() -> None:
    """Valid HMAC passes; bad secret or stale timestamp fails."""
    body = b'{"ok": true}'
    secret = "wechat_official-sec"
    sig = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    req = WebhookRequest(
        channel=ChannelKind.wechat_official,
        headers={"x-wechat-signature": sig, "x-webhook-timestamp": "1000"},
        body=body,
        received_at_ts=1005.0,
    )
    assert verify_wechat_official_signature(req, secret=secret) is True
    assert verify_wechat_official_signature(req, secret="wrong") is False

    stale = WebhookRequest(
        channel=ChannelKind.wechat_official,
        headers={"x-wechat-signature": sig, "x-webhook-timestamp": "100"},
        body=body,
        received_at_ts=1005.0,
    )
    assert verify_wechat_official_signature(stale, secret=secret) is False
