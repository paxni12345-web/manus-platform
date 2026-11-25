"""Runnable example `14_phone_agent`."""

from __future__ import annotations

import json
import os
from urllib.parse import urlparse


def build_config() -> dict[str, str]:
    """Read Iris API connection settings safely from environment variables."""
    api_base = os.environ.get("IRIS_API_BASE", "https://api.iris.example.com")
    parsed = urlparse(api_base)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError("IRIS_API_BASE must use https://")
    has_key = bool(os.environ.get("IRIS_API_KEY", "").strip())
    return {
        "example": "14_phone_agent",
        "description": "agent รับสายผ่าน Twilio (ต้องมีบัญชีทดสอบ)",
        "api_base": api_base,
        "api_key_configured": str(has_key).lower(),
    }


def main() -> None:
    """Print normalized configuration check."""
    print(json.dumps(build_config(), ensure_ascii=False))


if __name__ == "__main__":
    main()
