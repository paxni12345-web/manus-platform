"""ChannelAdapter protocol and webhook request envelope.

Callers: All channel adapters, registry, gateway, and contract tests.
Constraints: Adapters must verify signatures before parsing large payloads.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable

from packages.channels.capabilities import ChannelCapabilities
from packages.channels.messages import InboundMessage, OutboundMessage
from packages.contracts.channels import ChannelKind


@dataclass(frozen=True, slots=True)
class WebhookRequest:
    """Normalized HTTP webhook request passed to ChannelAdapter.verify/parse."""

    channel: ChannelKind
    headers: dict[str, str] = field(default_factory=dict)
    body: bytes = b""
    remote_ip: str = ""
    received_at_ts: float | None = None

    def header(self, name: str) -> str | None:
        """Case-insensitive header lookup."""
        target = name.lower()
        for key, value in self.headers.items():
            if key.lower() == target:
                return value
        return None


@dataclass(frozen=True, slots=True)
class SendResult:
    """Result returned by ChannelAdapter.send."""

    ok: bool
    provider_message_id: str | None = None
    error: str | None = None
    retryable: bool = False


@runtime_checkable
class ChannelAdapter(Protocol):
    """Interface implemented by all external messaging channel adapters."""

    channel: ChannelKind
    capabilities: ChannelCapabilities

    def verify(self, request: WebhookRequest, *, secret: str) -> bool:
        """Verify webhook authenticity (signature/nonce/timestamp) before parsing."""
        ...

    def parse(self, request: WebhookRequest) -> list[InboundMessage]:
        """Parse verified webhook request into normalized InboundMessage objects."""
        ...

    async def send(
        self,
        message: OutboundMessage,
        *,
        credentials: dict[str, Any] | None = None,
    ) -> SendResult:
        """Deliver an OutboundMessage to the external channel."""
        ...


__all__ = ["ChannelAdapter", "SendResult", "WebhookRequest"]
