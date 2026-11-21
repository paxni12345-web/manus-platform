"""Unit tests for packages/sandbox/toolserver/routers/takeover.py."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from packages.sandbox.toolserver.routers.takeover import build_takeover_router
from packages.sandbox.toolserver.services.input_injector import InputInjector
from packages.sandbox.toolserver.services.takeover_state import TakeoverStateMachine
from packages.sandbox.toolserver.services.vnc_server import VncServer


def test_takeover_router_auth_conflicts_and_ws() -> None:
    """Enforces token auth, 409 on activate without request, and WS input."""
    sm = TakeoverStateMachine()
    inj = InputInjector(takeover=sm)
    vnc = VncServer()
    app = FastAPI()
    app.include_router(build_takeover_router(sm, inj, vnc, required_token="tok-123"))
    client = TestClient(app)
    hdr = {"x-takeover-token": "tok-123"}

    assert client.get("/takeover/state").status_code == 401
    assert client.post("/takeover/activate", headers=hdr).status_code == 409

    req = client.post(
        "/takeover/request",
        headers=hdr,
        json={"task_id": "t1", "reason": "captcha", "url": "https://x.test"},
    )
    assert req.status_code == 200
    act = client.post("/takeover/activate", headers=hdr)
    assert act.status_code == 200 and act.json()["view_only"] is False

    with client.websocket_connect("/takeover/ws?token=tok-123") as ws:
        ws.send_json({"kind": "mouse_click", "x": 50, "y": 60, "seq": 1})
        assert ws.receive_json()["ok"] is True

    rel = client.post("/takeover/release", headers=hdr)
    assert rel.status_code == 200 and rel.json()["view_only"] is True
