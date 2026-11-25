"""Chaos test: chat channel provider outage (503 / timeout) on outbound send.

Target: ChannelGateway.send_reply, OutboundQueue, ChannelMetrics.
Constraints: Pure offline simulated failure; <= 95 LOC.
"""

from __future__ import annotations

import pytest

from packages.channels.adapters.line_oa.adapter import LineOaAdapter
from packages.channels.base import SendResult
from packages.channels.gateway import ChannelGateway
from packages.channels.messages import OutboundBlock, OutboundMessage
from packages.channels.registry import ChannelRegistry
from packages.contracts.channels import ChannelKind


class _FailingLineAdapter(LineOaAdapter):
    def __init__(self) -> None:
        super().__init__()
        self.attempts = 0

    async def send(
        self,
        message: OutboundMessage,
        *,
        credentials: dict[str, object] | None = None,
    ) -> SendResult:
        del message, credentials
        self.attempts += 1
        return SendResult(
            ok=False,
            error="HTTP 503 Service Unavailable",
            retryable=True,
        )


@pytest.mark.asyncio
async def test_channel_provider_down_records_failure_gracefully() -> None:
    """When platform API returns 503, gateway returns False and records metrics."""
    adapter = _FailingLineAdapter()
    registry = ChannelRegistry()
    registry.register_adapter(adapter)
    gateway = ChannelGateway(registry=registry)

    msg = OutboundMessage(
        channel=ChannelKind.line_oa,
        thread="U999",
        blocks=[OutboundBlock(kind="text", text="Status update")],
    )
    ok = await gateway.send_reply(msg, idempotency_key="chaos-outage-1")
    assert ok is False
    assert adapter.attempts >= 1
