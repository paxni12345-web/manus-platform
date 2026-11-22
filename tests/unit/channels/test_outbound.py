"""Unit tests for OutboundQueue idempotency and retries."""

from __future__ import annotations

from typing import Any

import pytest

from packages.channels.base import SendResult, WebhookRequest
from packages.channels.capabilities import get_capabilities
from packages.channels.messages import InboundMessage, OutboundBlock, OutboundMessage
from packages.channels.outbound import OutboundQueue
from packages.contracts.channels import ChannelKind


class _FlakyAdapter:
    channel = ChannelKind.telegram
    capabilities = get_capabilities(ChannelKind.telegram)

    def __init__(self) -> None:
        self.calls = 0

    def verify(self, request: WebhookRequest, *, secret: str) -> bool:
        return True

    def parse(self, request: WebhookRequest) -> list[InboundMessage]:
        return []

    async def send(
        self, message: OutboundMessage, *, credentials: dict[str, Any] | None = None
    ) -> SendResult:
        self.calls += 1
        if self.calls == 1:
            return SendResult(ok=False, error="temp", retryable=True)
        return SendResult(ok=True, provider_message_id="msg_ok")


@pytest.mark.asyncio
async def test_outbound_retries_once_and_dedupes_subsequent_delivery() -> None:
    adapter = _FlakyAdapter()
    queue = OutboundQueue(max_attempts=3)
    msg = OutboundMessage(
        channel=ChannelKind.telegram,
        thread="c1",
        blocks=[OutboundBlock(kind="text", text="hello")],
    )

    res1 = await queue.deliver(adapter, msg, idempotency_key="idem_1")
    assert res1.ok is True
    assert adapter.calls == 2

    res2 = await queue.deliver(adapter, msg, idempotency_key="idem_1")
    assert res2.ok is True
    assert adapter.calls == 2
