"""Locust load test for Phase 2 extension endpoints (schedules, memory, notifications).

Callers: Locust CLI (`locust -f tests/load/locustfile_ext.py`) during load runs.
Constraints: Uses bearer token from MANUS_API_TOKEN env var; <= 280 LOC; mypy strict.
"""

from __future__ import annotations

import os
import uuid
from typing import Any

from locust import HttpUser, between, tag, task


class ManusExtensionUser(HttpUser):
    """Simulated API user exercising schedules, memory, notifications, connectors."""

    wait_time = between(0.5, 2.0)

    def on_start(self) -> None:
        """Initialize bearer token headers and bounded local ID buffers."""
        token = os.environ.get("MANUS_API_TOKEN", "dev-load-token")
        self._headers: dict[str, str] = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
        self._schedule_ids: list[str] = []
        self._notification_ids: list[str] = []

    @tag("status")
    @task(1)
    def check_status_and_connectors(self) -> None:
        """Poll public extension status and connector catalog."""
        self.client.get("/v1/status", name="GET /v1/status")
        self.client.get(
            "/v1/connectors",
            headers=self._headers,
            name="GET /v1/connectors",
        )

    @tag("schedules")
    @task(3)
    def create_and_inspect_schedule(self) -> None:
        """Create a recurring schedule and inspect its recent job runs."""
        idem_key = f"sched-{uuid.uuid4().hex}"
        headers = {**self._headers, "Idempotency-Key": idem_key}
        payload = {
            "name": f"load-digest-{idem_key[:8]}",
            "kind": "cron",
            "cron_expr": "0 9 * * 1-5",
            "timezone": "Asia/Bangkok",
            "misfire_policy": "skip",
            "prompt": "Summarize overnight operational metrics.",
        }

        with self.client.post(
            "/v1/schedules",
            json=payload,
            headers=headers,
            name="POST /v1/schedules",
            catch_response=True,
        ) as resp:
            if resp.status_code not in (200, 201):
                resp.failure(f"Unexpected status {resp.status_code}: {resp.text[:160]}")
                return
            data: Any = resp.json()
            sid = data.get("id") if isinstance(data, dict) else None
            if isinstance(sid, str) and sid:
                self._schedule_ids.append(sid)
                if len(self._schedule_ids) > 20:
                    self._schedule_ids.pop(0)
                resp.success()
            else:
                resp.failure("Missing schedule id in response JSON")
                return

        self.client.get(
            f"/v1/schedules/{sid}/runs",
            headers=self._headers,
            name="GET /v1/schedules/{id}/runs",
        )

    @tag("schedules")
    @task(2)
    def list_schedules(self) -> None:
        """List active schedules for the authenticated user/org."""
        self.client.get(
            "/v1/schedules?limit=20",
            headers=self._headers,
            name="GET /v1/schedules",
        )

    @tag("memory")
    @task(3)
    def search_knowledge_and_memory(self) -> None:
        """List user memory items and query pgvector-backed knowledge search."""
        self.client.get(
            "/v1/memory/items?limit=20",
            headers=self._headers,
            name="GET /v1/memory/items",
        )
        search_payload = {
            "query": "Q4 revenue summary and regional metrics",
            "k": 5,
        }
        with self.client.post(
            "/v1/knowledge/search",
            json=search_payload,
            headers=self._headers,
            name="POST /v1/knowledge/search",
            catch_response=True,
        ) as resp:
            if resp.status_code != 200:
                resp.failure(f"Knowledge search status {resp.status_code}")
                return
            data: Any = resp.json()
            if not isinstance(data, (dict, list)):
                resp.failure("Unexpected knowledge search payload shape")
                return
            resp.success()

    @tag("notifications")
    @task(2)
    def poll_and_mark_notifications_read(self) -> None:
        """Fetch unread notifications and mark a batch as read."""
        with self.client.get(
            "/v1/notifications?unread_only=true&limit=10",
            headers=self._headers,
            name="GET /v1/notifications",
            catch_response=True,
        ) as resp:
            if resp.status_code != 200:
                resp.failure(f"Notifications status {resp.status_code}")
                return
            data: Any = resp.json()
            items = data.get("items") if isinstance(data, dict) else None
            if isinstance(items, list):
                ids = [
                    item["id"]
                    for item in items
                    if isinstance(item, dict) and isinstance(item.get("id"), str)
                ]
                self._notification_ids = ids[:10]
            resp.success()

        if self._notification_ids:
            self.client.post(
                "/v1/notifications/read",
                json={"notification_ids": self._notification_ids},
                headers=self._headers,
                name="POST /v1/notifications/read",
            )
            self._notification_ids.clear()
