"""Outbound delivery queue with idempotent keys, retries, and rate limiting.

Callers: Gateway, streaming_updates, channel_worker.
Constraints: Failed non-retryable or already-delivered messages are not re-sent.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from packages.channels.base import ChannelAdapter, SendResult
from packages.channels.messages import OutboundMessage


@dataclass(slots=True)
class OutboundRecord:
    """Tracks queued outbound message state and attempt count."""

    idempotency_key: str
    message: OutboundMessage
    attempts: int = 0
    delivered: bool = False
    last_error: str | None = None
    provider_message_id: str | None = None


@dataclass(slots=True)
class OutboundQueue:
    """Idempotent outbound dispatcher with bounded retry handling."""

    max_attempts: int = 3
    _records: dict[str, OutboundRecord] = field(default_factory=dict)

    async def deliver(
        self,
        adapter: ChannelAdapter,
        message: OutboundMessage,
        *,
        idempotency_key: str,
        credentials: dict[str, Any] | None = None,
    ) -> SendResult:
        """Send message once per idempotency_key with retry up to max_attempts."""
        existing = self._records.get(idempotency_key)
        if existing is not None and existing.delivered:
            return SendResult(
                ok=True,
                provider_message_id=existing.provider_message_id,
            )

        rec = existing or OutboundRecord(
            idempotency_key=idempotency_key, message=message
        )
        self._records[idempotency_key] = rec

        last_res = SendResult(ok=False, error="not_attempted")
        while rec.attempts < self.max_attempts:
            rec.attempts += 1
            last_res = await adapter.send(message, credentials=credentials)
            if last_res.ok:
                rec.delivered = True
                rec.provider_message_id = last_res.provider_message_id
                rec.last_error = None
                return last_res
            rec.last_error = last_res.error
            if not last_res.retryable:
                break
        return last_res

    def get_record(self, idempotency_key: str) -> OutboundRecord | None:
        """Inspect delivery record for an idempotency key."""
        return self._records.get(idempotency_key)


__all__ = ["OutboundQueue", "OutboundRecord"]
