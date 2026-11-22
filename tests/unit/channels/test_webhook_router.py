"""Unit tests for fast-acknowledge webhook_router."""

from __future__ import annotations

import pytest

from packages.channels.adapters import LineOaAdapter
from packages.channels.adapters.line_oa.signature import compute_line_signature
from packages.channels.base import WebhookRequest
from packages.channels.registry import ChannelRegistry
from packages.channels.webhook_router import handle_fast_webhook
from packages.contracts.channels import ChannelKind


@pytest.mark.asyncio
async def test_fast_webhook_returns_200_ack_and_enqueues_background_work() -> None:
    reg = ChannelRegistry()
    reg.register_adapter(LineOaAdapter())
    queued: list[str] = []

    async def _enqueue(req: WebhookRequest, org_id: str) -> None:
        queued.append(f"{org_id}:{req.channel.value}")

    body = b'{"events":[]}'
    req = WebhookRequest(
        channel=ChannelKind.line_oa,
        headers={"X-Line-Signature": compute_line_signature(body, "sec")},
        body=body,
    )
    ack = await handle_fast_webhook(
        req, registry=reg, secret="sec", enqueue=_enqueue, org_id="org_1"
    )
    assert ack.status == "accepted"
    assert ack.queued is True
    assert queued == ["org_1:line_oa"]
