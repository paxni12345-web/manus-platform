"""Integration test: inbound/outbound telephony webhooks and outbound policy."""

from __future__ import annotations

from datetime import datetime

import pytest

from packages.contracts.realtime import CallState
from packages.realtime.audio.frames import AudioFrame
from packages.realtime.telephony.call_state import CallStateMachine
from packages.realtime.telephony.outbound_policy import (
    OutboundCallPolicy,
    OutboundPolicyConfig,
)
from packages.realtime.telephony.sip_gateway import SipGatewayAdapter, SipTrunkConfig
from packages.realtime.telephony.twilio_media import TwilioMediaAdapter


@pytest.mark.integration
def test_telephony_inbound_outbound_webhooks_and_policy() -> None:
    sip = SipGatewayAdapter(SipTrunkConfig(host="sip.example.com"))
    inbound = sip.accept_inbound(from_ref="+66810000001", to_ref="+6620000000")
    sm = CallStateMachine(inbound)
    assert sm.state == CallState.ringing
    assert sm.transition(CallState.answered).state == CallState.answered
    assert sm.transition(CallState.on_hold).state == CallState.on_hold
    assert sm.transition(CallState.answered).state == CallState.answered
    completed = sip.hangup(inbound.call_id, duration_seconds=45)
    assert completed.state == CallState.completed
    assert completed.duration_seconds == 45

    with pytest.raises(ValueError, match="Invalid call state transition"):
        CallStateMachine(completed).transition(CallState.ringing)

    # Twilio webhook HMAC-SHA1 verification + mu-law audio roundtrip
    webhook_url = "https://api.example.com/v1/telephony/twilio/webhook"
    params = {"CallSid": "CA123", "From": "+66810000001", "To": "+6620000000"}
    secret = "twilio-auth-secret"
    sig = TwilioMediaAdapter.compute_signature(webhook_url, params, secret)
    assert TwilioMediaAdapter.verify_webhook_signature(webhook_url, params, sig, secret)
    assert not TwilioMediaAdapter.verify_webhook_signature(
        webhook_url, params, "bad-sig", secret
    )

    frame_8k = AudioFrame(pcm=b"\x00\x10" * 160, sample_rate=8000, channels=1, ts_ms=20)
    encoded = TwilioMediaAdapter.encode_media_event("MZ123", frame_8k)
    decoded = TwilioMediaAdapter.decode_media_event(encoded)
    assert decoded is not None
    assert decoded.sample_rate == 8000
    assert len(decoded.pcm) == len(frame_8k.pcm)

    # Outbound policy enforcement
    policy = OutboundCallPolicy(
        OutboundPolicyConfig(daily_cap=1, dnc_numbers=frozenset({"+66899999999"}))
    )
    daytime = datetime(2026, 11, 26, 14, 0)
    nighttime = datetime(2026, 11, 26, 22, 30)

    assert policy.check_allowed(
        to_number="+66811111111", campaign_id="camp-1", local_dt=daytime
    ) == (False, "campaign_not_approved")

    policy.approve_campaign("camp-1")
    assert policy.check_allowed(
        to_number="+66899999999", campaign_id="camp-1", local_dt=daytime
    ) == (False, "dnc_listed")
    assert policy.check_allowed(
        to_number="+66811111111", campaign_id="camp-1", local_dt=nighttime
    ) == (False, "quiet_hours")

    policy.authorize_and_count(
        to_number="+66811111111", campaign_id="camp-1", local_dt=daytime
    )
    with pytest.raises(PermissionError, match="daily_cap_exceeded"):
        policy.authorize_and_count(
            to_number="+66822222222", campaign_id="camp-1", local_dt=daytime
        )
