"""Spec-driven webhook signature verification and event normalization.

Callers: API webhook ingestion endpoints.
Constraints: Verifies HMAC signatures according to SpecWebhookConfig and blocks
replayed event IDs.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import time
from typing import Any

import jmespath  # type: ignore[import-untyped]

from packages.connectors.spec_engine.schema import SpecWebhookConfig
from packages.connectors.webhook_ingest import (
    ConnectorWebhookEvent,
    WebhookSignatureError,
)


class SpecWebhookVerifier:
    """Verifies incoming provider webhooks using rules declared in spec.yaml."""

    def __init__(self, provider: str, config: SpecWebhookConfig) -> None:
        self._provider = provider
        self._config = config
        self._seen_events: set[str] = set()

    def verify_and_normalize(
        self,
        *,
        secret: str,
        raw_body: bytes,
        headers: dict[str, str],
        payload: dict[str, Any],
        now_ts: float | None = None,
    ) -> ConnectorWebhookEvent:
        """Verify HMAC signature and replay protection, returning normalized event."""
        norm = {k.lower(): v for k, v in headers.items()}
        sig_header = self._config.signature_header.lower()
        sig = norm.get(sig_header, "")
        if not sig:
            raise WebhookSignatureError(
                f"Missing webhook signature header {self._config.signature_header!r}"
            )

        current = now_ts if now_ts is not None else time.time()
        self._verify_signature(
            secret=secret,
            raw_body=raw_body,
            headers=norm,
            provided_sig=sig,
            now_ts=current,
        )

        raw_id = jmespath.search(self._config.event_id_path, payload)
        event_id = str(raw_id) if raw_id else hashlib.sha256(raw_body).hexdigest()
        dedupe_key = f"{self._provider}:{event_id}"
        if dedupe_key in self._seen_events:
            raise WebhookSignatureError(f"Replayed webhook event: {dedupe_key}")
        self._seen_events.add(dedupe_key)

        raw_type = jmespath.search(self._config.event_type_path, payload)
        event_type = str(raw_type) if raw_type else "event"

        return ConnectorWebhookEvent(
            provider=self._provider,
            event_id=event_id,
            event_type=event_type,
            payload=payload,
        )

    def _verify_signature(
        self,
        *,
        secret: str,
        raw_body: bytes,
        headers: dict[str, str],
        provided_sig: str,
        now_ts: float,
    ) -> None:
        algo = self._config.algorithm
        if algo == "slack-v0":
            ts_header = (
                self._config.timestamp_header or "x-slack-request-timestamp"
            ).lower()
            ts_raw = headers.get(ts_header, "")
            if (
                not ts_raw.isdigit()
                or abs(now_ts - int(ts_raw)) > self._config.max_skew_seconds
            ):
                raise WebhookSignatureError("Stale or missing webhook timestamp")
            basestring = f"v0:{ts_raw}:".encode() + raw_body
            digest = hmac.new(
                secret.encode("utf-8"), basestring, hashlib.sha256
            ).hexdigest()
            expected = f"v0={digest}"
        elif algo == "line-b64":
            raw_digest = hmac.new(
                secret.encode("utf-8"), raw_body, hashlib.sha256
            ).digest()
            expected = base64.b64encode(raw_digest).decode("ascii")
        elif algo == "hmac-sha1":
            hex_digest = hmac.new(
                secret.encode("utf-8"), raw_body, hashlib.sha1
            ).hexdigest()
            expected = f"{self._config.prefix}{hex_digest}"
        else:
            hex_digest = hmac.new(
                secret.encode("utf-8"), raw_body, hashlib.sha256
            ).hexdigest()
            expected = f"{self._config.prefix}{hex_digest}"

        if not hmac.compare_digest(provided_sig, expected):
            raise WebhookSignatureError(
                f"Invalid webhook signature for {self._provider!r}"
            )


__all__ = ["SpecWebhookVerifier"]
