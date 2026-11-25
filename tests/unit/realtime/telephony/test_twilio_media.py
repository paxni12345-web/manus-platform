"""Unit tests for TwilioMediaAdapter webhook signature verification."""

from __future__ import annotations

from packages.realtime.telephony.twilio_media import TwilioMediaAdapter


def test_twilio_webhook_signature_verification() -> None:
    url = "https://api.example.com/v1/telephony/twilio/voice"
    params = {"CallSid": "CA123", "From": "+66812345678", "To": "+6620001111"}
    token = "test-twilio-auth-token"
    sig = TwilioMediaAdapter.compute_signature(url, params, token)

    assert TwilioMediaAdapter.verify_webhook_signature(url, params, sig, token) is True
    assert (
        TwilioMediaAdapter.verify_webhook_signature(url, params, "bad-sig", token)
        is False
    )
    assert (
        TwilioMediaAdapter.verify_webhook_signature(
            url, {"CallSid": "TAMPERED"}, sig, token
        )
        is False
    )
