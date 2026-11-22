"""HMAC-verified, size-bounded, idempotent inbound webhook trigger handler.

Callers: API public trigger hook router, TriggerIngestWorker, and unit tests.
Constraints: Invalid HMAC raises AppError(TRIGGER_SIGNATURE_INVALID) -> HTTP 401.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass
from typing import Any, Final

from packages.contracts.errors import AppError, ErrorCode

MAX_WEBHOOK_BYTES: Final[int] = 256 * 1024


@dataclass(frozen=True, slots=True)
class WebhookTriggerEvent:
    """Verified, parsed inbound webhook trigger payload."""

    trigger_id: str
    idempotency_key: str
    payload: dict[str, Any]
    duplicate: bool = False


class WebhookDedupeStore:
    """In-memory idempotency key tracker for webhook deliveries."""

    def __init__(self, *, max_keys: int = 10_000) -> None:
        self._max_keys = max(1, max_keys)
        self._seen: dict[str, None] = {}

    def claim(self, key: str) -> bool:
        """Return True if key is newly claimed, False if already seen."""
        if key in self._seen:
            return False
        self._seen[key] = None
        if len(self._seen) > self._max_keys:
            oldest = next(iter(self._seen))
            del self._seen[oldest]
        return True


def verify_webhook_trigger(
    *,
    trigger_id: str,
    secret: str,
    signature_header: str,
    raw_body: bytes,
    idempotency_key: str | None = None,
    dedupe_store: WebhookDedupeStore | None = None,
) -> WebhookTriggerEvent:
    """Verify HMAC-SHA256 signature, size cap, JSON body, and idempotency."""
    if len(raw_body) > MAX_WEBHOOK_BYTES:
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            f"Webhook payload exceeds {MAX_WEBHOOK_BYTES} bytes",
        )
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    provided = signature_header.removeprefix("sha256=").strip()
    if not provided or not hmac.compare_digest(expected, provided):
        raise AppError(
            ErrorCode.TRIGGER_SIGNATURE_INVALID,
            "Invalid webhook trigger signature",
        )

    try:
        parsed = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise AppError(
            ErrorCode.VALIDATION_ERROR, "Webhook body must be valid JSON"
        ) from exc
    if not isinstance(parsed, dict):
        raise AppError(
            ErrorCode.VALIDATION_ERROR, "Webhook JSON payload must be an object"
        )

    idem = (
        idempotency_key.strip()
        if idempotency_key and idempotency_key.strip()
        else hashlib.sha256(raw_body).hexdigest()
    )
    is_dup = False
    if dedupe_store is not None:
        is_dup = not dedupe_store.claim(f"{trigger_id}:{idem}")

    return WebhookTriggerEvent(
        trigger_id=trigger_id,
        idempotency_key=idem,
        payload=parsed,
        duplicate=is_dup,
    )


__all__ = [
    "MAX_WEBHOOK_BYTES",
    "WebhookDedupeStore",
    "WebhookTriggerEvent",
    "verify_webhook_trigger",
]
