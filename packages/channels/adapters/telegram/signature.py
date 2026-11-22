"""Telegram Bot webhook secret-token and timestamp verifier."""

from __future__ import annotations

import hmac
import time

from packages.channels.base import WebhookRequest


def verify_telegram_signature(
    request: WebhookRequest,
    *,
    secret: str,
    max_skew_seconds: int = 300,
) -> bool:
    """Verify X-Telegram-Bot-Api-Secret-Token in constant time."""
    if not secret:
        return False
    provided = request.header("x-telegram-bot-api-secret-token")
    if not provided:
        return False
    if not hmac.compare_digest(provided.strip(), secret):
        return False
    ts_header = request.header("x-telegram-timestamp")
    if ts_header is not None:
        try:
            ts = float(ts_header)
        except ValueError:
            return False
        now = time.time() if request.received_at_ts is None else request.received_at_ts
        if abs(now - ts) > max_skew_seconds:
            return False
    return True


__all__ = ["verify_telegram_signature"]
