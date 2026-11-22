"""Signature unit tests for LINE Official Account."""

from __future__ import annotations

from packages.channels.adapters.line_oa.signature import (
    compute_line_signature,
    verify_line_signature,
)
from packages.channels.base import WebhookRequest
from packages.contracts.channels import ChannelKind


def test_line_signature_valid_and_invalid() -> None:
    body = b'{"events":[]}'
    sig = compute_line_signature(body, "secret_1")
    ok_req = WebhookRequest(
        channel=ChannelKind.line_oa,
        headers={"X-Line-Signature": sig},
        body=body,
    )
    assert verify_line_signature(ok_req, secret="secret_1") is True
    assert verify_line_signature(ok_req, secret="wrong") is False

    missing_req = WebhookRequest(channel=ChannelKind.line_oa, body=body)
    assert verify_line_signature(missing_req, secret="secret_1") is False
