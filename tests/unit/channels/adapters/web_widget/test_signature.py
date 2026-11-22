"""Signature unit tests for Web Chat Widget."""

from __future__ import annotations

from packages.channels.adapters.web_widget.signature import (
    compute_widget_signature,
    verify_widget_signature,
)
from packages.channels.base import WebhookRequest
from packages.contracts.channels import ChannelKind


def test_web_widget_signature_and_timestamp() -> None:
    body = b'{"text":"hi"}'
    ts = "1700000000"
    nonce = "n123"
    sig = compute_widget_signature(body, secret="w_sec", timestamp=ts, nonce=nonce)

    req = WebhookRequest(
        channel=ChannelKind.web_widget,
        headers={
            "X-Widget-Signature": sig,
            "X-Widget-Timestamp": ts,
            "X-Widget-Nonce": nonce,
        },
        body=body,
        received_at_ts=1700000010.0,
    )
    assert verify_widget_signature(req, secret="w_sec") is True
    assert verify_widget_signature(req, secret="wrong") is False
