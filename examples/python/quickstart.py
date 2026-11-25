"""Python SDK example `quickstart` (สร้างงาน→รอ→ดาวน์โหลดผลลัพธ์)."""

from __future__ import annotations

import os

from agent_sdk import Client


def main() -> None:
    """Execute example `quickstart` using IRIS environment variables."""
    base_url = os.environ.get("IRIS_API_BASE", "https://api.iris.example.com")
    api_key = os.environ.get("IRIS_API_KEY", "")
    client = Client(base_url=base_url, api_key=api_key)
    page = client.tasks.list()
    print(f"{len(page.get('items', []))} tasks listed")


if __name__ == "__main__":
    main()
