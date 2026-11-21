"""Signed provider webhook verification and replay-protected normalization.

Callers: API webhook/trigger ingestion endpoints.
Constraints: Verifies provider HMAC signatures and rejects replayed event IDs.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import time
from dataclasses import dataclass
from typing import Any


class WebhookSignatureError(ValueError):
    """Raised when an incoming provider webhook signature or replay check fails."""


@dataclass(frozen=True, slots=True)
class ConnectorWebhookEvent:
    """Normalized connector event emitted to scheduler/triggers."""

    provider: str
    event_id: str
    event_type: str
    payload: dict[str, Any]


class WebhookIngestor:
    """Verifies HMAC signatures and prevents replay attacks per provider."""

    def __init__(self, *, max_skew_seconds: int = 300) -> None:
        self._max_skew_seconds = max_skew_seconds
        self._seen_events: dict[str, float] = {}

    def verify_and_normalize(
        self,
        *,
        provider: str,
        secret: str,
        raw_body: bytes,
        headers: dict[str, str],
        payload: dict[str, Any],
        now_ts: float | None = None,
    ) -> ConnectorWebhookEvent:
        """Verify provider signature and replay window, returning normalized event."""
        norm_headers = {k.lower(): v for k, v in headers.items()}
        current = now_ts if now_ts is not None else time.time()

        if provider == "github":
            self._verify_github(secret, raw_body, norm_headers)
            event_id = norm_headers.get("x-github-delivery", "")
            event_type = norm_headers.get("x-github-event", "unknown")
        elif provider == "slack":
            self._verify_slack(secret, raw_body, norm_headers, current)
            event_id = str(payload.get("event_id", ""))
            event_type = str(payload.get("type", "event_callback"))
        elif provider == "line":
            self._verify_line(secret, raw_body, norm_headers)
            event_id = str(
                payload.get("webhookEventId") or hashlib.sha256(raw_body).hexdigest()
            )
            event_type = str(payload.get("type", "message"))
        else:
            self._verify_generic_hmac(secret, raw_body, norm_headers)
            event_id = str(
                payload.get("event_id") or hashlib.sha256(raw_body).hexdigest()
            )
            event_type = str(payload.get("type", "event"))

        if not event_id:
            raise WebhookSignatureError("Missing webhook event_id for replay guard")
        dedupe_key = f"{provider}:{event_id}"
        if dedupe_key in self._seen_events:
            raise WebhookSignatureError(f"Replayed webhook event: {dedupe_key}")
        self._seen_events[dedupe_key] = current

        return ConnectorWebhookEvent(
            provider=provider,
            event_id=event_id,
            event_type=event_type,
            payload=payload,
        )

    @staticmethod
    def _verify_github(secret: str, raw_body: bytes, headers: dict[str, str]) -> None:
        sig = headers.get("x-hub-signature-256", "")
        expected = (
            "sha256="
            + hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
        )
        if not hmac.compare_digest(sig, expected):
            raise WebhookSignatureError("Invalid GitHub webhook signature")

    def _verify_slack(
        self, secret: str, raw_body: bytes, headers: dict[str, str], now_ts: float
    ) -> None:
        ts_raw = headers.get("x-slack-request-timestamp", "")
        sig = headers.get("x-slack-signature", "")
        if not ts_raw.isdigit() or abs(now_ts - int(ts_raw)) > self._max_skew_seconds:
            raise WebhookSignatureError("Stale or missing Slack webhook timestamp")
        basestring = f"v0:{ts_raw}:".encode() + raw_body
        expected = (
            "v0="
            + hmac.new(secret.encode("utf-8"), basestring, hashlib.sha256).hexdigest()
        )
        if not hmac.compare_digest(sig, expected):
            raise WebhookSignatureError("Invalid Slack webhook signature")

    @staticmethod
    def _verify_line(secret: str, raw_body: bytes, headers: dict[str, str]) -> None:
        sig = headers.get("x-line-signature", "")
        digest = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).digest()
        expected = base64.b64encode(digest).decode("ascii")
        if not hmac.compare_digest(sig, expected):
            raise WebhookSignatureError("Invalid LINE webhook signature")

    @staticmethod
    def _verify_generic_hmac(
        secret: str, raw_body: bytes, headers: dict[str, str]
    ) -> None:
        sig = headers.get("x-signature-256", "")
        expected = hmac.new(
            secret.encode("utf-8"), raw_body, hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(sig, expected):
            raise WebhookSignatureError("Invalid webhook signature")


__all__ = ["ConnectorWebhookEvent", "WebhookIngestor", "WebhookSignatureError"]
