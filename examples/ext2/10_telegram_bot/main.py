"""Runnable example: Telegram Bot (`telegram`) webhook verification & task dispatch."""

from __future__ import annotations

import hmac
import http.client
import json
import os
from typing import Any
from urllib.parse import urlparse


def verify_telegram_secret(header_token: str, expected_secret: str) -> bool:
    """Verify `X-Telegram-Bot-Api-Secret-Token` in constant time."""
    return hmac.compare_digest(header_token, expected_secret)


def create_iris_task(prompt: str, api_base: str, api_key: str) -> dict[str, Any]:
    """Dispatch a fast Iris task from an inbound Telegram message."""
    parsed = urlparse(api_base)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError("api_base must be a valid https:// URL")
    payload = json.dumps(
        {"prompt": prompt, "mode": "fast", "channel": "telegram"}
    ).encode()
    conn = http.client.HTTPSConnection(parsed.netloc, timeout=10)
    try:
        conn.request(
            "POST",
            f"{parsed.path.rstrip('/')}/api/v1/tasks",
            body=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
        )
        resp = conn.getresponse()
        result: dict[str, Any] = json.loads(resp.read().decode())
        return result
    finally:
        conn.close()


def main() -> None:
    """Verify sample Telegram webhook secret locally."""
    secret = os.environ.get("TELEGRAM_WEBHOOK_SECRET", "demo-tg-secret")
    if not verify_telegram_secret(secret, secret):
        raise RuntimeError("Telegram webhook secret check failed")
    print("Telegram webhook secret check passed.")


if __name__ == "__main__":
    main()
