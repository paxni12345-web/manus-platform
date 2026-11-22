"""LINE Official Account webhook HMAC-SHA256 signature verifier."""

from __future__ import annotations

import base64
import hashlib
import hmac

from packages.channels.base import WebhookRequest


def compute_line_signature(body: bytes, secret: str) -> str:
    """Compute base64-encoded HMAC-SHA256 signature for LINE webhook body."""
    digest = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).digest()
    return base64.b64encode(digest).decode("ascii")


def verify_line_signature(request: WebhookRequest, *, secret: str) -> bool:
    """Verify X-Line-Signature in constant time before parsing body."""
    if not secret:
        return False
    provided = request.header("x-line-signature")
    if not provided:
        return False
    expected = compute_line_signature(request.body, secret)
    return hmac.compare_digest(provided.strip(), expected)


__all__ = ["compute_line_signature", "verify_line_signature"]
