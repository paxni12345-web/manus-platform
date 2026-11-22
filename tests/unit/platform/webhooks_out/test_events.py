"""Unit tests for `packages.platform.webhooks_out.events`."""

from __future__ import annotations

from packages.platform.webhooks_out.events import project_event


def test_project_event_strips_internal_and_secret_fields() -> None:
    payload = project_event(
        event_id="ev-1",
        event_type="task.completed",
        occurred_at="2026-11-22T00:00:00Z",
        data={
            "task_id": "t-1",
            "secret": "leaked",
            "nested": {"access_token": "tok", "status": "ok"},
            "_internal": 123,
        },
    )
    assert payload.data == {"task_id": "t-1", "nested": {"status": "ok"}}
