"""Integration test: signed inbound webhook -> ChannelGateway -> task -> outbound reply.

Target: ChannelGateway, LineOAAdapter, EventDeduplicator, SessionMap.
Constraints: Pure offline mocked adapter delivery; <= 130 LOC.
"""

from __future__ import annotations

import json

import pytest

from packages.channels.adapters.line_oa.adapter import LineOaAdapter
from packages.channels.adapters.line_oa.signature import compute_line_signature
from packages.channels.base import SendResult, WebhookRequest
from packages.channels.gateway import ChannelGateway
from packages.channels.messages import InboundMessage, OutboundMessage
from packages.channels.registry import ChannelRegistry
from packages.contracts.channels import ChannelKind


class _MockLineAdapter(LineOaAdapter):
    def __init__(self) -> None:
        super().__init__()
        self.sent: list[OutboundMessage] = []

    async def send(
        self,
        message: OutboundMessage,
        *,
        credentials: dict[str, object] | None = None,
    ) -> SendResult:
        del credentials
        self.sent.append(message)
        return SendResult(ok=True, provider_message_id="msg-line-1")


@pytest.mark.asyncio
async def test_channel_inbound_to_task_and_outbound_reply() -> None:
    """Signed LINE webhook creates one task, deduplicates replay, and sends reply."""
    secret = "line-channel-secret-xyz"
    adapter = _MockLineAdapter()
    registry = ChannelRegistry()
    registry.register_adapter(adapter)

    dispatched: list[tuple[str, str, str]] = []

    async def dispatch_task(
        task_id: str, msg: InboundMessage, user_id: str
    ) -> str | None:
        dispatched.append((task_id, msg.text, user_id))
        return f"Task {task_id} accepted: {msg.text}"

    gateway = ChannelGateway(registry=registry, task_dispatcher=dispatch_task)

    payload = json.dumps(
        {
            "events": [
                {
                    "type": "message",
                    "message": {"type": "text", "id": "ev-line-1", "text": "สรุปยอดขาย"},
                    "source": {"type": "user", "userId": "U12345"},
                    "replyToken": "rt-1",
                }
            ]
        }
    ).encode("utf-8")
    sig = compute_line_signature(payload, secret)
    req = WebhookRequest(
        channel=ChannelKind.line_oa,
        headers={"x-line-signature": sig},
        body=payload,
    )

    res1 = await gateway.handle_webhook(req, secret=secret)
    assert res1.accepted is True
    assert res1.processed_events == 1
    assert res1.deduped_events == 0
    assert len(res1.created_task_ids) == 1
    assert len(res1.replies) == 1
    assert len(dispatched) == 1

    ok = await gateway.send_reply(res1.replies[0], idempotency_key="reply-1")
    assert ok is True
    assert len(adapter.sent) == 1
    assert "สรุปยอดขาย" in adapter.sent[0].blocks[0].text

    res2 = await gateway.handle_webhook(req, secret=secret)
    assert res2.deduped_events == 1
    assert res2.processed_events == 0
    assert len(dispatched) == 1
