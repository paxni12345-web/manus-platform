"""Unit tests for apps/worker/channel_worker.py verifying crash/resume idempotency."""

from __future__ import annotations

import json
from typing import Any

import pytest

from apps.worker.channel_worker import ChannelJob, ChannelWorker
from packages.channels.adapters.line_oa.adapter import LineOaAdapter
from packages.channels.adapters.line_oa.signature import compute_line_signature
from packages.channels.base import SendResult, WebhookRequest
from packages.channels.gateway import ChannelGateway
from packages.channels.messages import InboundMessage, OutboundMessage
from packages.channels.registry import ChannelRegistry
from packages.contracts.channels import ChannelKind


@pytest.mark.asyncio
async def test_channel_worker_resume_does_not_duplicate_replies() -> None:
    sent: list[OutboundMessage] = []

    class _SpyAdapter(LineOaAdapter):
        async def send(
            self, message: OutboundMessage, *, credentials: dict[str, Any] | None = None
        ) -> SendResult:
            sent.append(message)
            return SendResult(ok=True, provider_message_id="msg_1")

    reg = ChannelRegistry()
    reg.register_adapter(_SpyAdapter())

    async def _dispatch(task_id: str, msg: InboundMessage, user_id: str) -> str:
        _ = (task_id, user_id)
        return f"Reply: {msg.text}"

    gateway = ChannelGateway(registry=reg, task_dispatcher=_dispatch)
    worker = ChannelWorker(gateway=gateway)

    body = json.dumps(
        {
            "events": [
                {
                    "type": "message",
                    "webhookEventId": "evt_worker_1",
                    "source": {"type": "user", "userId": "U1"},
                    "message": {"type": "text", "text": "hello"},
                }
            ]
        }
    ).encode("utf-8")
    req = WebhookRequest(
        channel=ChannelKind.line_oa,
        headers={"X-Line-Signature": compute_line_signature(body, "sec")},
        body=body,
    )
    job = ChannelJob(job_id="job_1", request=req, secret="sec")

    res1 = await worker.process_job(job)
    assert res1.processed_events == 1
    assert len(sent) == 1

    # Re-running same job after crash/resume must not send duplicate reply
    res2 = await worker.process_job(job)
    assert res2.deduped_events == 1
    assert len(sent) == 1
