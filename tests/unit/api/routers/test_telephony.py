"""Unit tests for apps/api/routers/telephony.py (HMAC signature & approval)."""

from __future__ import annotations

import json

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.telephony import (
    TelephonyStore,
    compute_telephony_signature,
    router,
)


def test_telephony_webhook_signature_and_outbound_approval() -> None:
    """Reject invalid HMAC signatures and unapproved outbound calls."""
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    store = TelephonyStore(webhook_secret="test-secret-key")
    app.state.telephony_store = store
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id="user_a", email="a@test", name="A"
    )
    client = TestClient(app)

    payload = json.dumps(
        {
            "call_id": "call_1",
            "from_ref": "+66810000001",
            "to_ref": "+6620000001",
        }
    ).encode("utf-8")

    # Missing or invalid signature must be rejected with 401
    assert (
        client.post("/v1/telephony/webhooks/inbound", content=payload).status_code
        == 401
    )
    assert (
        client.post(
            "/v1/telephony/webhooks/inbound",
            content=payload,
            headers={"X-Telephony-Signature": "bad-sig"},
        ).status_code
        == 401
    )

    # Valid signature succeeds
    sig = compute_telephony_signature(payload, "test-secret-key")
    r_in = client.post(
        "/v1/telephony/webhooks/inbound",
        content=payload,
        headers={"X-Telephony-Signature": f"sha256={sig}"},
    )
    assert r_in.status_code == 200
    assert r_in.json()["call"]["state"] == "ringing"

    # Outbound call without campaign approval is rejected (409)
    r_unapproved = client.post(
        "/v1/telephony/calls/outbound",
        json={
            "from_ref": "+6620000001",
            "to_ref": "+66810000002",
            "campaign_approved": False,
        },
    )
    assert r_unapproved.status_code == 409

    # Outbound call with campaign approval succeeds
    r_approved = client.post(
        "/v1/telephony/calls/outbound",
        json={
            "from_ref": "+6620000001",
            "to_ref": "+66810000002",
            "campaign_id": "camp_1",
            "campaign_approved": True,
        },
    )
    assert r_approved.status_code == 200
    assert r_approved.json()["campaign_approved"] is True
