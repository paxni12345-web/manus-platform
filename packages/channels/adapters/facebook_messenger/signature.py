"""Facebook Messenger webhook signature and timestamp replay verifier."""

from __future__ import annotations

import hashlib
import hmac
import time

from packages.channels.base import WebhookRequest


def verify_facebook_messenger_signature(
    request: WebhookRequest,
    *,
    secret: str,
    max_skew_seconds: int = 300,
) -> bool:
    """Verify webhook HMAC signature header and optional timestamp."""
    if not secret:
        return False
    provided = request.header("x-hub-signature-256")
    if not provided:
        return False
    expected = hmac.new(
        secret.encode("utf-8"),
        request.body,
        hashlib.sha256,
    ).hexdigest()
    cleaned = provided.removeprefix("sha256=").strip()
    if not hmac.compare_digest(cleaned, expected):
        return False
    ts_header = request.header("x-webhook-timestamp")
    if ts_header is not None:
        try:
            ts_val = float(ts_header)
        except ValueError:
            return False
        now = time.time() if request.received_at_ts is None else request.received_at_ts
        if abs(now - ts_val) > max_skew_seconds:
            return False
    return True


__all__ = ["verify_facebook_messenger_signature"]
