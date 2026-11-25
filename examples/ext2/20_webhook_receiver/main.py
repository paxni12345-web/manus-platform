"""Runnable example: webhook receiver with HMAC-SHA256 & replay-window check."""

from __future__ import annotations

import hashlib
import hmac
import os
import time


def verify_signed_webhook(
    payload: bytes,
    timestamp_sec: int,
    signature_hex: str,
    signing_key: str,
    *,
    now_sec: int | None = None,
    max_skew_sec: int = 300,
) -> bool:
    """Verify `t=<ts>,v1=<hmac>` webhook signature within replay window."""
    current = int(time.time()) if now_sec is None else now_sec
    if abs(current - timestamp_sec) > max_skew_sec:
        return False
    signed = f"{timestamp_sec}.".encode() + payload
    expected = hmac.new(signing_key.encode(), signed, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_hex)


def main() -> None:
    """Demonstrate webhook signature verification and replay rejection."""
    signing_key = os.environ.get("IRIS_WEBHOOK_KEY", "demo-signing-key")
    now = 1_700_000_000
    body = b'{"event":"task.completed","task_id":"tsk_123"}'
    sig = hmac.new(
        signing_key.encode(),
        f"{now}.".encode() + body,
        hashlib.sha256,
    ).hexdigest()

    valid = verify_signed_webhook(body, now, sig, signing_key, now_sec=now + 10)
    expired = verify_signed_webhook(body, now, sig, signing_key, now_sec=now + 600)
    if not valid or expired:
        raise RuntimeError("Webhook verification check failed")
    print("Webhook signature & replay checks passed.")


if __name__ == "__main__":
    main()
