"""Unit tests for synchronous agent_sdk.Client using respx."""

from __future__ import annotations

import httpx
import pytest
import respx
from agent_sdk.client import Client
from agent_sdk.errors import NotFoundError


@respx.mock
def test_sync_client_all_methods_with_respx() -> None:
    base = "https://api.test.local"
    respx.post(f"{base}/v1/tasks").mock(
        return_value=httpx.Response(
            200, json={"id": "t1", "prompt": "hi", "mode": "fast", "status": "queued"}
        )
    )
    respx.get(f"{base}/v1/tasks/t1").mock(
        return_value=httpx.Response(200, json={"id": "t1", "status": "running"})
    )
    respx.get(f"{base}/v1/tasks").mock(
        return_value=httpx.Response(
            200,
            json={"items": [{"id": "t1", "status": "running"}], "has_more": False},
        )
    )
    respx.post(f"{base}/v1/tasks/t1/cancel").mock(
        return_value=httpx.Response(200, json={"ok": True})
    )
    respx.post(f"{base}/v1/tasks/t1/messages").mock(
        return_value=httpx.Response(200, json={"ok": True})
    )
    respx.get(f"{base}/v1/schedules").mock(
        return_value=httpx.Response(
            200,
            json={
                "schedules": [{"id": "s1", "name": "daily", "cron_expr": "0 * * * *"}]
            },
        )
    )
    respx.post(f"{base}/v1/schedules").mock(
        return_value=httpx.Response(
            200, json={"id": "s1", "name": "daily", "cron_expr": "0 * * * *"}
        )
    )
    respx.delete(f"{base}/v1/schedules/s1").mock(
        return_value=httpx.Response(200, json={"deleted": True})
    )
    respx.get(f"{base}/v1/api-keys").mock(
        return_value=httpx.Response(200, json=[{"id": "k1", "name": "ci"}])
    )
    respx.post(f"{base}/v1/api-keys").mock(
        return_value=httpx.Response(
            200, json={"id": "k1", "name": "ci", "key": "sk-secret"}
        )
    )
    respx.delete(f"{base}/v1/api-keys/k1").mock(
        return_value=httpx.Response(200, json={"ok": True})
    )
    respx.get(f"{base}/v1/orgs").mock(
        return_value=httpx.Response(200, json={"orgs": [{"id": "o1", "slug": "acme"}]})
    )
    respx.post(f"{base}/v1/orgs").mock(
        return_value=httpx.Response(200, json={"id": "o1", "slug": "acme"})
    )
    respx.get(f"{base}/v1/skills").mock(
        return_value=httpx.Response(200, json={"skills": [{"id": "s1"}]})
    )
    respx.get(f"{base}/v1/connectors").mock(
        return_value=httpx.Response(200, json={"accounts": [{"id": "c1"}]})
    )
    respx.get(f"{base}/v1/tasks/t1/events").mock(
        return_value=httpx.Response(
            200,
            text='id: 1\nevent: task.completed\ndata: {"ok": true}\n\n',
        )
    )
    respx.get(f"{base}/v1/tasks/missing").mock(
        return_value=httpx.Response(
            404, json={"code": "NOT_FOUND_TASK", "message": "not found"}
        )
    )

    with Client(base_url=base, api_key="sk-1234567890") as client:
        assert "sk-1...90" in repr(client)
        assert client.tasks.create(prompt="hi", idempotency_key="idem-1").id == "t1"
        assert client.tasks.get("t1").status == "running"
        assert len(client.tasks.list(status="running", limit=10).items) == 1
        assert client.tasks.cancel("t1").ok is True
        assert client.messages.send("t1", content="go").ok is True
        assert client.schedules.list()[0].id == "s1"
        assert (
            client.schedules.create(name="daily", cron_expr="0 * * * *", prompt="p").id
            == "s1"
        )
        assert client.schedules.delete("s1") == {"deleted": True}
        assert client.keys.list()[0].id == "k1"
        assert client.keys.create(name="ci", scopes=["tasks:read"]).key == "sk-secret"
        assert client.keys.revoke("k1").ok is True
        assert client.org.list()[0]["slug"] == "acme"
        assert client.org.create(name="Acme", slug="acme")["id"] == "o1"
        assert client.extensions.list_skills()[0]["id"] == "s1"
        assert client.extensions.list_connectors()[0]["id"] == "c1"
        events = list(client.stream_events("t1"))
        assert len(events) == 1
        assert events[0].event == "task.completed"
        with pytest.raises(NotFoundError):
            client.tasks.get("missing")
