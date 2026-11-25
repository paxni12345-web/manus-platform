"""Incoming webhook HMAC-SHA256 signature computation and verification."""

from __future__ import annotations

import hashlib
import hmac


def compute_webhook_signature(payload: bytes | str, secret: str) -> str:
    """Compute a lowercase hex HMAC-SHA256 signature for ``payload``."""
    raw = payload.encode("utf-8") if isinstance(payload, str) else payload
    return hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()


def verify_webhook_signature(
    payload: bytes | str,
    signature: str,
    secret: str,
) -> bool:
    """Verify an incoming webhook HMAC-SHA256 signature in constant time."""
    if not secret or not signature:
        return False
    candidate = signature.strip()
    if candidate.lower().startswith("sha256="):
        candidate = candidate[7:]
    expected = compute_webhook_signature(payload, secret)
    return hmac.compare_digest(expected, candidate.lower())
