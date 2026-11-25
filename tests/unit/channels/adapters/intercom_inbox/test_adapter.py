"""Adapter unit tests for Intercom Inbox."""

from __future__ import annotations

import hashlib
import hmac
from pathlib import Path

import pytest

from packages.channels.adapters.intercom_inbox.adapter import IntercomInboxAdapter
from packages.channels.base import WebhookRequest
from packages.channels.messages import OutboundBlock, OutboundMessage
from packages.contracts.channels import ChannelKind

_FIXTURE = (
    Path(__file__).resolve().parents[5]
    / "packages/channels/adapters/intercom_inbox/fixtures/payloads.json"
)


@pytest.mark.asyncio
async def test_intercom_inbox_adapter_verify_parse_and_send() -> None:
    """Adapter verifies HMAC, parses fixture, and sends outbound message."""
    adapter = IntercomInboxAdapter()
    body = _FIXTURE.read_bytes()
    secret = "intercom_inbox-secret"
    sig = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    req = WebhookRequest(
        channel=ChannelKind.intercom_inbox,
        headers={"x-hub-signature": sig},
        body=body,
    )
    assert adapter.verify(req, secret=secret) is True
    msgs = adapter.parse(req)
    assert len(msgs) == 1
    assert msgs[0].external_user == "ext-user-1"

    res = await adapter.send(
        OutboundMessage(
            channel=ChannelKind.intercom_inbox,
            thread="thread-1",
            blocks=[OutboundBlock(kind="text", text="Done")],
        )
    )
    assert res.ok is True
