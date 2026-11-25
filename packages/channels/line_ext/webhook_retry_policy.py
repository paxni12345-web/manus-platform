"""LINE webhook redelivery deduplicator using webhookEventId."""

from __future__ import annotations

import time
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class WebhookDispatchPlan:
    """Decision for handling an incoming LINE webhook event."""

    event_id: str
    is_duplicate: bool
    should_enqueue: bool
    http_status: int = 200


class WebhookDeduplicator:
    """TTL-backed deduplicator preventing duplicate jobs on LINE redelivery."""

    def __init__(self, *, ttl_seconds: int = 3600) -> None:
        self._ttl_seconds = max(60, ttl_seconds)
        self._seen: dict[str, float] = {}

    def _evict_expired(self, now: float) -> None:
        expired = [k for k, exp in self._seen.items() if exp <= now]
        for key in expired:
            self._seen.pop(key, None)

    def check_and_record(
        self,
        webhook_event_id: str,
        *,
        is_redelivery: bool = False,
    ) -> WebhookDispatchPlan:
        """Record webhookEventId if unseen and return fast-200 dispatch decision."""
        now = time.monotonic()
        self._evict_expired(now)
        key = webhook_event_id.strip()
        if not key:
            raise ValueError("webhook_event_id must be non-empty")

        if key in self._seen:
            return WebhookDispatchPlan(
                event_id=key,
                is_duplicate=True,
                should_enqueue=False,
                http_status=200,
            )

        self._seen[key] = now + self._ttl_seconds
        _ = is_redelivery
        return WebhookDispatchPlan(
            event_id=key,
            is_duplicate=False,
            should_enqueue=True,
            http_status=200,
        )


__all__ = ["WebhookDeduplicator", "WebhookDispatchPlan"]
