"""Unit tests for apps/api/routers/previews.py (IDOR + signed preview tokens)."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.previews import router


def test_previews_router_idor_and_signed_tokens() -> None:
    """Verify only task owner can access/delete previews and tokens validate."""
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)

    current_user = {"user": AuthenticatedUser(id="user_a", email="a@test", name="A")}
    app.dependency_overrides[get_current_user] = lambda: current_user["user"]
    app.state.branch_tasks_store = {"task_1": {"owner_id": "user_a"}}
    client = TestClient(app)

    created = client.post(
        "/v1/tasks/task_1/previews",
        json={"port": 3000, "target_url": "http://127.0.0.1:3000"},
    )
    assert created.status_code == 200
    payload = created.json()
    preview_id = payload["preview"]["preview_id"]
    token = payload["token"]
    assert payload["preview"]["sandbox_attr"] == "allow-scripts allow-forms"
    assert "allow-same-origin" not in payload["preview"]["sandbox_attr"]

    # Owner with valid token succeeds
    ok_get = client.get(
        f"/v1/tasks/task_1/previews/{preview_id}",
        params={"token": token},
    )
    assert ok_get.status_code == 200

    # Owner with tampered token fails 401
    bad_tok = client.get(
        f"/v1/tasks/task_1/previews/{preview_id}",
        params={"token": f"{token}-tampered"},
    )
    assert bad_tok.status_code == 401

    # Another user cannot list, get, or delete
    current_user["user"] = AuthenticatedUser(id="user_b", email="b@test", name="B")
    assert client.get("/v1/tasks/task_1/previews").status_code == 403
    assert client.get(f"/v1/tasks/task_1/previews/{preview_id}").status_code == 403
    assert client.delete(f"/v1/tasks/task_1/previews/{preview_id}").status_code == 403

    # Owner deletes cleanly
    current_user["user"] = AuthenticatedUser(id="user_a", email="a@test", name="A")
    deleted = client.delete(f"/v1/tasks/task_1/previews/{preview_id}")
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True
    assert client.get(f"/v1/tasks/task_1/previews/{preview_id}").status_code == 404
