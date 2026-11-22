"""Fast-acknowledge webhook handler dispatching heavy work to background queue.

Callers: apps/api/routers/channel_webhooks.py and unit tests.
Constraints: Verifies signature immediately and enqueues job so HTTP returns <3s.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from packages.channels.base import WebhookRequest
from packages.channels.registry import ChannelRegistry
from packages.contracts.errors import AppError, ErrorCode

BackgroundEnqueueFn = Callable[[WebhookRequest, str], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class WebhookAck:
    """Fast-ack response returned immediately after signature verification."""

    status: str
    channel: str
    queued: bool


async def handle_fast_webhook(
    request: WebhookRequest,
    *,
    registry: ChannelRegistry,
    secret: str,
    enqueue: BackgroundEnqueueFn,
    org_id: str = "default",
) -> WebhookAck:
    """Verify signature first, enqueue background work, and return fast 200 ack."""
    adapter = registry.get_adapter(request.channel, org_id=org_id)
    if not adapter.verify(request, secret=secret):
        raise AppError(
            ErrorCode.TRIGGER_SIGNATURE_INVALID,
            f"Invalid webhook signature for {request.channel.value}.",
        )
    await enqueue(request, org_id)
    return WebhookAck(
        status="accepted",
        channel=request.channel.value,
        queued=True,
    )


__all__ = ["BackgroundEnqueueFn", "WebhookAck", "handle_fast_webhook"]
