"""Adapter unit tests for SMS (Twilio)."""

from __future__ import annotations

import hashlib
import hmac
from pathlib import Path

import pytest

from packages.channels.adapters.sms_twilio.adapter import SmsTwilioAdapter
from packages.channels.base import WebhookRequest
from packages.channels.messages import OutboundBlock, OutboundMessage
from packages.contracts.channels import ChannelKind

_FIXTURE = (
    Path(__file__).resolve().parents[5]
    / "packages/channels/adapters/sms_twilio/fixtures/payloads.json"
)


@pytest.mark.asyncio
async def test_sms_twilio_adapter_verify_parse_and_send() -> None:
    """Adapter verifies HMAC, parses fixture, and sends outbound message."""
    adapter = SmsTwilioAdapter()
    body = _FIXTURE.read_bytes()
    secret = "sms_twilio-secret"
    sig = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    req = WebhookRequest(
        channel=ChannelKind.sms_twilio,
        headers={"x-twilio-signature": sig},
        body=body,
    )
    assert adapter.verify(req, secret=secret) is True
    msgs = adapter.parse(req)
    assert len(msgs) == 1
    assert msgs[0].external_user == "ext-user-1"

    res = await adapter.send(
        OutboundMessage(
            channel=ChannelKind.sms_twilio,
            thread="thread-1",
            blocks=[OutboundBlock(kind="text", text="Done")],
        )
    )
    assert res.ok is True
