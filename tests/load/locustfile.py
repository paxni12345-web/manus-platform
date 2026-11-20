"""Locust load test simulating concurrent API task creation, SSE streaming, and files.

Callers: Locust CLI (`locust -f tests/load/locustfile.py`) during load runs.
Constraints: Uses bearer token from MANUS_API_TOKEN env var; < 250 LOC; mypy strict.
"""

from __future__ import annotations

import os
import uuid
from typing import Any

from locust import HttpUser, between, tag, task


class ManusPlatformUser(HttpUser):
    """Simulated API user exercising health, task creation, SSE events, and files."""

    wait_time = between(0.5, 2.0)

    def on_start(self) -> None:
        """Initialize bearer token headers and seed initial task ID if created."""
        token = os.environ.get("MANUS_API_TOKEN", "dev-load-token")
        self._headers: dict[str, str] = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
        self._prompt = os.environ.get(
            "MANUS_SAMPLE_PROMPT",
            "Summarize quarterly sales metrics in three bullet points.",
        )
        self._task_ids: list[str] = []

    @tag("health")
    @task(2)
    def check_health(self) -> None:
        """Poll API liveness probe."""
        self.client.get("/healthz", name="GET /healthz")

    @tag("tasks")
    @task(3)
    def create_and_inspect_task(self) -> None:
        """Submit a new agent task with Idempotency-Key and poll its detail view."""
        idem_key = f"load-{uuid.uuid4().hex}"
        headers = {**self._headers, "Idempotency-Key": idem_key}
        payload = {"prompt": self._prompt, "mode": "fast"}

        with self.client.post(
            "/v1/tasks",
            json=payload,
            headers=headers,
            name="POST /v1/tasks",
            catch_response=True,
        ) as resp:
            if resp.status_code not in (200, 201):
                resp.failure(f"Unexpected status {resp.status_code}: {resp.text[:160]}")
                return
            data: Any = resp.json()
            tid = data.get("id") if isinstance(data, dict) else None
            if isinstance(tid, str) and tid:
                self._task_ids.append(tid)
                if len(self._task_ids) > 20:
                    self._task_ids.pop(0)
                resp.success()
            else:
                resp.failure("Missing task id in response JSON")
                return

        self.client.get(
            f"/v1/tasks/{tid}",
            headers=self._headers,
            name="GET /v1/tasks/{id}",
        )

    @tag("sse")
    @task(2)
    def tail_task_events(self) -> None:
        """Open SSE event stream briefly and read initial frames without hanging."""
        if not self._task_ids:
            self.client.get(
                "/v1/tasks?limit=10",
                headers=self._headers,
                name="GET /v1/tasks",
            )
            return

        tid = self._task_ids[-1]
        sse_headers = {
            "Authorization": self._headers["Authorization"],
            "Accept": "text/event-stream",
            "Last-Event-ID": "0",
        }
        with self.client.get(
            f"/v1/tasks/{tid}/events",
            headers=sse_headers,
            stream=True,
            timeout=5.0,
            name="GET /v1/tasks/{id}/events",
            catch_response=True,
        ) as resp:
            if resp.status_code != 200:
                resp.failure(f"SSE status {resp.status_code}")
                return
            for idx, _line in enumerate(resp.iter_lines(decode_unicode=True)):
                if idx >= 10:
                    break
            resp.success()

    @tag("files")
    @task(1)
    def list_task_files(self) -> None:
        """Query workspace files/deliverables for a recently created task."""
        if not self._task_ids:
            return
        tid = self._task_ids[-1]
        self.client.get(
            f"/v1/tasks/{tid}/files",
            headers=self._headers,
            name="GET /v1/tasks/{id}/files",
        )
