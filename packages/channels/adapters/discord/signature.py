"""Discord Interactions Ed25519 + timestamp replay signature verifier."""

from __future__ import annotations

import time

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from packages.channels.base import WebhookRequest


def verify_discord_signature(
    request: WebhookRequest,
    *,
    secret: str,
    max_skew_seconds: int = 300,
) -> bool:
    """Verify X-Signature-Ed25519 and X-Signature-Timestamp."""
    if not secret:
        return False
    sig_hex = request.header("x-signature-ed25519")
    ts_str = request.header("x-signature-timestamp")
    if not sig_hex or not ts_str:
        return False
    try:
        ts_val = float(ts_str)
        now = time.time() if request.received_at_ts is None else request.received_at_ts
        if abs(now - ts_val) > max_skew_seconds:
            return False
        pub = Ed25519PublicKey.from_public_bytes(bytes.fromhex(secret))
        sig_bytes = bytes.fromhex(sig_hex)
        pub.verify(sig_bytes, ts_str.encode("utf-8") + request.body)
        return True
    except (ValueError, InvalidSignature):
        return False


__all__ = ["verify_discord_signature"]
