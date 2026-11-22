"""Unit tests for `packages.platform.webhooks_out.signer`."""

from __future__ import annotations

from packages.platform.webhooks_out.signer import sign_webhook, verify_webhook


def test_webhook_signer_verifies_valid_and_rejects_expired_or_tampered() -> None:
    body = b'{"event":"task.done"}'
    header, ts = sign_webhook(secret="whsec", payload_bytes=body, timestamp=1000)

    assert (
        verify_webhook(
            secret="whsec",
            payload_bytes=body,
            signature_header=header,
            now_ts=1050,
        )
        is True
    )
    assert (
        verify_webhook(
            secret="wrong",
            payload_bytes=body,
            signature_header=header,
            now_ts=1050,
        )
        is False
    )
    assert (
        verify_webhook(
            secret="whsec",
            payload_bytes=body,
            signature_header=header,
            now_ts=2000,
        )
        is False
    )
