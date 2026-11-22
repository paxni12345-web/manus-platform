"""Adapter unit tests for LINE Official Account."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.channels.adapters.line_oa.adapter import LineOaAdapter
from packages.channels.adapters.line_oa.signature import compute_line_signature
from packages.channels.base import WebhookRequest
from packages.channels.messages import OutboundBlock, OutboundMessage
from packages.contracts.channels import ChannelKind

_FIXTURE = (
    Path(__file__).resolve().parents[5]
    / "packages/channels/adapters/line_oa/fixtures/payloads.json"
)


@pytest.mark.asyncio
async def test_line_adapter_verify_parse_and_send() -> None:
    adapter = LineOaAdapter()
    body = _FIXTURE.read_bytes()
    req = WebhookRequest(
        channel=ChannelKind.line_oa,
        headers={"X-Line-Signature": compute_line_signature(body, "sec")},
        body=body,
    )
    assert adapter.verify(req, secret="sec") is True
    msgs = adapter.parse(req)
    assert len(msgs) == 2
    assert msgs[0].text == "Summarize today's report"
    assert msgs[1].is_group is True
    assert msgs[1].postback is not None
    assert msgs[1].postback.action_id == "approve"

    res = await adapter.send(
        OutboundMessage(
            channel=ChannelKind.line_oa,
            thread="U_sanitized_user_1",
            blocks=[OutboundBlock(kind="text", text="Done")],
        )
    )
    assert res.ok is True
