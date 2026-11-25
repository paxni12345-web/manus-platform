"""Unit tests for webhook HMAC-SHA256 signature verification."""

from __future__ import annotations

from agent_sdk.webhooks import compute_webhook_signature, verify_webhook_signature


def test_webhook_signature_roundtrip_and_invalid_rejection() -> None:
    secret = "whsec_test_123"
    payload = '{"event":"task.completed","task_id":"t1"}'
    sig = compute_webhook_signature(payload, secret)

    assert verify_webhook_signature(payload, sig, secret) is True
    assert (
        verify_webhook_signature(payload.encode("utf-8"), f"sha256={sig}", secret)
        is True
    )
    assert verify_webhook_signature(payload, sig.upper(), secret) is True

    # Tampered payload, wrong signature, or empty secret/signature must fail
    assert verify_webhook_signature(payload + " ", sig, secret) is False
    assert verify_webhook_signature(payload, "deadbeef", secret) is False
    assert verify_webhook_signature(payload, "", secret) is False
    assert verify_webhook_signature(payload, sig, "") is False
