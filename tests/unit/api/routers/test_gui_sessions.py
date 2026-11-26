"""Unit tests for apps/api/routers/gui_sessions.py (IDOR & 401 expired stream token)."""

from __future__ import annotations

import time

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.gui_sessions import router
from apps.api.services.gui_service import GuiService, GuiSessionStore


def _build_app() -> tuple[FastAPI, dict[str, AuthenticatedUser], GuiService]:
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    current = {"user": AuthenticatedUser(id="user_a", email="a@test", name="A")}
    app.dependency_overrides[get_current_user] = lambda: current["user"]
    service = GuiService(GuiSessionStore())
    app.state.gui_service = service
    return app, current, service


def test_gui_sessions_idor_and_expired_stream_token() -> None:
    """Enforce owner IDOR across routes and return 401 on expired stream tokens."""
    app, current, service = _build_app()
    client = TestClient(app)

    created = client.post("/gui-sessions", json={"task_id": "task_01"})
    assert created.status_code == 201
    sid = created.json()["id"]

    # Owner can mint token and connect to stream
    tok_resp = client.post(f"/gui-sessions/{sid}/stream-token")
    assert tok_resp.status_code == 200
    token = tok_resp.json()["token"]
    stream_ok = client.get(f"/gui-sessions/{sid}/stream", params={"token": token})
    assert stream_ok.status_code == 200
    assert stream_ok.json()["connected"] is True

    # Expired stream token returns 401
    expired_token, _ = service.issue_stream_token(
        sid, "user_a", ttl_seconds=1, now_ts=int(time.time()) - 10
    )
    stream_exp = client.get(
        f"/gui-sessions/{sid}/stream", params={"token": expired_token}
    )
    assert stream_exp.status_code == 401

    # Different user gets 403 IDOR on get, stream, takeover, and delete
    current["user"] = AuthenticatedUser(id="user_b", email="b@test", name="B")
    assert client.get(f"/gui-sessions/{sid}").status_code == 403
    assert (
        client.get(f"/gui-sessions/{sid}/stream", params={"token": token}).status_code
        == 403
    )
    assert (
        client.post(
            f"/gui-sessions/{sid}/takeover", json={"action": "takeover"}
        ).status_code
        == 403
    )
    assert client.delete(f"/gui-sessions/{sid}").status_code == 403

    # Owner can takeover, resume, and delete
    current["user"] = AuthenticatedUser(id="user_a", email="a@test", name="A")
    tk = client.post(
        f"/gui-sessions/{sid}/takeover",
        json={"action": "takeover", "reason": "captcha"},
    )
    assert tk.status_code == 200
    assert tk.json()["state"] == "takeover_active"
    assert client.delete(f"/gui-sessions/{sid}").status_code == 200
