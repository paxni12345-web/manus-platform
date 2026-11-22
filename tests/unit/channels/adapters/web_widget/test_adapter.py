"""Adapter unit tests for Web Chat Widget."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.channels.adapters.web_widget.adapter import WebWidgetAdapter
from packages.channels.adapters.web_widget.signature import compute_widget_signature
from packages.channels.base import WebhookRequest
from packages.channels.messages import OutboundBlock, OutboundMessage
from packages.contracts.channels import ChannelKind

_FIXTURE = (
    Path(__file__).resolve().parents[5]
    / "packages/channels/adapters/web_widget/fixtures/payloads.json"
)


@pytest.mark.asyncio
async def test_web_widget_adapter_verify_parse_and_send() -> None:
    adapter = WebWidgetAdapter()
    body = _FIXTURE.read_bytes()
    ts = "1700000000"
    sig = compute_widget_signature(body, secret="w_sec", timestamp=ts, nonce="n1")
    req = WebhookRequest(
        channel=ChannelKind.web_widget,
        headers={
            "X-Widget-Signature": sig,
            "X-Widget-Timestamp": ts,
            "X-Widget-Nonce": "n1",
        },
        body=body,
        received_at_ts=1700000002.0,
    )
    assert adapter.verify(req, secret="w_sec") is True
    msgs = adapter.parse(req)
    assert len(msgs) == 1
    assert msgs[0].text == "Help me analyze Q4 metrics"

    res = await adapter.send(
        OutboundMessage(
            channel=ChannelKind.web_widget,
            thread="sess_sanitized_1",
            blocks=[OutboundBlock(kind="text", text="Here is your summary")],
        )
    )
    assert res.ok is True
