"""Runnable example: LINE OA (`line_oa`) webhook signature check & Iris reply."""

from __future__ import annotations

import base64
import hashlib
import hmac
import http.client
import json
import os
from typing import Any
from urllib.parse import urlparse


def verify_line_signature(body: bytes, signature: str, channel_secret: str) -> bool:
    """Verify `X-Line-Signature` using HMAC-SHA256 + Base64."""
    digest = hmac.new(channel_secret.encode(), body, hashlib.sha256).digest()
    expected = base64.b64encode(digest).decode("ascii")
    return hmac.compare_digest(expected, signature)


def forward_to_iris(
    event: dict[str, Any], api_base: str, api_key: str
) -> dict[str, Any]:
    """Forward normalized LINE OA message event to Iris channels API."""
    parsed = urlparse(api_base)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError("api_base must be a valid https:// URL")
    payload = json.dumps({"channel": "line_oa", "event": event}).encode()
    conn = http.client.HTTPSConnection(parsed.netloc, timeout=10)
    try:
        conn.request(
            "POST",
            f"{parsed.path.rstrip('/')}/api/v1/channels/line_oa/webhook",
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
    """Demonstrate signature verification on a sample LINE OA event."""
    secret = os.environ.get("LINE_CHANNEL_SECRET", "demo-secret")
    sample_body = json.dumps(
        {
            "events": [
                {
                    "type": "message",
                    "replyToken": "demo-reply-token",
                    "message": {"type": "text", "text": "สรุปยอดขายวันนี้"},
                }
            ]
        }
    ).encode()
    sig = base64.b64encode(
        hmac.new(secret.encode(), sample_body, hashlib.sha256).digest()
    ).decode("ascii")
    if not verify_line_signature(sample_body, sig, secret):
        raise RuntimeError("LINE OA signature verification failed")
    print("LINE OA signature verified:", sig[:12] + "...")


if __name__ == "__main__":
    main()
