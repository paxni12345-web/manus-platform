"""Signature unit tests for Microsoft Teams Bot."""

from __future__ import annotations

import hashlib
import hmac

from packages.channels.adapters.microsoft_teams.signature import (
    verify_microsoft_teams_signature,
)
from packages.channels.base import WebhookRequest
from packages.contracts.channels import ChannelKind


def test_microsoft_teams_signature_valid_invalid_and_replay() -> None:
    """Valid HMAC passes; bad secret or stale timestamp fails."""
    body = b'{"ok": true}'
    secret = "microsoft_teams-sec"
    sig = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    req = WebhookRequest(
        channel=ChannelKind.microsoft_teams,
        headers={"x-teams-signature": sig, "x-webhook-timestamp": "1000"},
        body=body,
        received_at_ts=1005.0,
    )
    assert verify_microsoft_teams_signature(req, secret=secret) is True
    assert verify_microsoft_teams_signature(req, secret="wrong") is False

    stale = WebhookRequest(
        channel=ChannelKind.microsoft_teams,
        headers={"x-teams-signature": sig, "x-webhook-timestamp": "100"},
        body=body,
        received_at_ts=1005.0,
    )
    assert verify_microsoft_teams_signature(stale, secret=secret) is False
