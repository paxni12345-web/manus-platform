"""Unit tests for apps/api/routers/channel_webhooks.py (401 before body read)."""

from __future__ import annotations

import json

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.channel_webhooks import router
from packages.channels.adapters.line_oa.signature import compute_line_signature


def test_webhook_rejects_missing_signature_with_401_before_large_body() -> None:
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.state.channel_webhook_secrets = {"line_oa": "line-secret"}
    client = TestClient(app)

    large_body = b'{"events": []}' + (b" " * (2 * 1024 * 1024))
    res = client.post(
        "/v1/channels/line_oa/webhook",
        content=large_body,
        headers={"Content-Type": "application/json"},
    )
    assert res.status_code == 401


def test_webhook_accepts_valid_signature() -> None:
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.state.channel_webhook_secrets = {"line_oa": "line-secret"}
    client = TestClient(app)

    body = json.dumps({"events": []}).encode("utf-8")
    sig = compute_line_signature(body, "line-secret")
    res = client.post(
        "/v1/channels/line_oa/webhook",
        content=body,
        headers={
            "Content-Type": "application/json",
            "X-Line-Signature": sig,
        },
    )
    assert res.status_code == 200
    assert res.json()["queued"] is True
