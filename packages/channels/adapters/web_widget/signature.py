"""Web Chat Widget HMAC-SHA256 + timestamp + nonce signature verifier."""

from __future__ import annotations

import hashlib
import hmac
import time

from packages.channels.base import WebhookRequest


def compute_widget_signature(
    body: bytes,
    *,
    secret: str,
    timestamp: str,
    nonce: str = "",
) -> str:
    """Compute sha256=<hex> HMAC signature for web widget webhook."""
    signed = f"{timestamp}.{nonce}.".encode() + body
    digest = hmac.new(secret.encode("utf-8"), signed, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def verify_widget_signature(
    request: WebhookRequest,
    *,
    secret: str,
    max_skew_seconds: int = 300,
) -> bool:
    """Verify X-Widget-Signature and X-Widget-Timestamp in constant time."""
    if not secret:
        return False
    provided = request.header("x-widget-signature")
    ts_str = request.header("x-widget-timestamp")
    nonce = request.header("x-widget-nonce") or ""
    if not provided or not ts_str:
        return False
    try:
        ts_val = float(ts_str)
    except ValueError:
        return False
    now = time.time() if request.received_at_ts is None else request.received_at_ts
    if abs(now - ts_val) > max_skew_seconds:
        return False
    expected = compute_widget_signature(
        request.body, secret=secret, timestamp=ts_str, nonce=nonce
    )
    return hmac.compare_digest(provided.strip(), expected)


__all__ = ["compute_widget_signature", "verify_widget_signature"]
