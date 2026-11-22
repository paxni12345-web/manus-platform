"""Unit tests for apps/api/routers/triggers.py."""

from __future__ import annotations

import hashlib
import hmac

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.triggers import router


def test_triggers_router_verifies_hmac_signature() -> None:
    """Accepts valid HMAC-SHA256 webhook and rejects invalid signature."""
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.state.triggers_store = {"trig-1": {"secret": "whsec_test"}}
    client = TestClient(app)

    payload = b'{"event":"push"}'
    sig = "sha256=" + hmac.new(b"whsec_test", payload, hashlib.sha256).hexdigest()

    ok = client.post(
        "/v1/triggers/trig-1/webhook",
        content=payload,
        headers={"X-Hub-Signature-256": sig},
    )
    assert ok.status_code == 200 and ok.json()["accepted"] is True

    bad = client.post(
        "/v1/triggers/trig-1/webhook",
        content=payload,
        headers={"X-Hub-Signature-256": "sha256=bad"},
    )
    assert bad.status_code == 401
