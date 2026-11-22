"""HMAC-SHA256 + timestamp signer and verifier for outbound webhooks.

Callers: WebhookDispatcher and webhook receiver tests.
Constraints: Rejects expired timestamps outside max_skew_seconds (replay guard).
"""

from __future__ import annotations

import hashlib
import hmac
import time


def sign_webhook(
    *, secret: str, payload_bytes: bytes, timestamp: int | None = None
) -> tuple[str, int]:
    """Compute (signature_header, timestamp) using HMAC-SHA256 over `t.payload`."""
    ts = timestamp if timestamp is not None else int(time.time())
    signed = f"{ts}.".encode() + payload_bytes
    sig = hmac.new(secret.encode("utf-8"), signed, hashlib.sha256).hexdigest()
    return (f"t={ts},v1={sig}", ts)


def verify_webhook(
    *,
    secret: str,
    payload_bytes: bytes,
    signature_header: str,
    max_skew_seconds: int = 300,
    now_ts: int | None = None,
) -> bool:
    """Verify HMAC-SHA256 signature and timestamp freshness."""
    parts = dict(
        item.split("=", 1) for item in signature_header.split(",") if "=" in item
    )
    ts_str = parts.get("t", "")
    v1 = parts.get("v1", "")
    if not ts_str.isdigit() or not v1:
        return False
    ts = int(ts_str)
    current = now_ts if now_ts is not None else int(time.time())
    if abs(current - ts) > max_skew_seconds:
        return False
    expected, _ = sign_webhook(secret=secret, payload_bytes=payload_bytes, timestamp=ts)
    expected_sig = expected.split("v1=", 1)[1]
    return hmac.compare_digest(v1, expected_sig)


__all__ = ["sign_webhook", "verify_webhook"]
