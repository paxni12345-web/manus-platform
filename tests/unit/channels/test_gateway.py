"""Unit tests for ChannelGateway end-to-end deduplication and task routing."""

from __future__ import annotations

import json

import pytest

from packages.channels.adapters import LineOaAdapter
from packages.channels.adapters.line_oa.signature import compute_line_signature
from packages.channels.base import WebhookRequest
from packages.channels.gateway import ChannelGateway
from packages.channels.messages import InboundMessage
from packages.channels.registry import ChannelRegistry
from packages.contracts.channels import ChannelKind


@pytest.mark.asyncio
async def test_gateway_dedupes_duplicate_webhook_and_creates_single_task() -> None:
    reg = ChannelRegistry()
    reg.register_adapter(LineOaAdapter())
    dispatched: list[str] = []

    async def _dispatch(task_id: str, msg: InboundMessage, user_id: str) -> str:
        dispatched.append(f"{task_id}:{msg.text}")
        return f"ack:{msg.text}"

    gw = ChannelGateway(registry=reg, task_dispatcher=_dispatch)
    body = json.dumps(
        {
            "events": [
                {
                    "type": "message",
                    "webhookEventId": "evt_gw_1",
                    "source": {"type": "user", "userId": "U1"},
                    "message": {"type": "text", "text": "hello"},
                }
            ]
        }
    ).encode()
    req = WebhookRequest(
        channel=ChannelKind.line_oa,
        headers={"X-Line-Signature": compute_line_signature(body, "sec")},
        body=body,
    )

    r1 = await gw.handle_webhook(req, secret="sec")
    r2 = await gw.handle_webhook(req, secret="sec")
    assert r1.processed_events == 1
    assert len(r1.created_task_ids) == 1
    assert r2.processed_events == 0
    assert r2.deduped_events == 1
    assert len(dispatched) == 1
