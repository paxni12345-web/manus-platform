"""Unit tests for apps/api/routers/learning.py (IDOR + consent disable)."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.learning import router


def test_learning_router_idor_and_consent_disable_stops_proposals() -> None:
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)

    current_user = {"user": AuthenticatedUser(id="user_a", email="a@test", name="A")}
    app.dependency_overrides[get_current_user] = lambda: current_user["user"]
    client = TestClient(app)

    # Disabled by default -> creating proposal fails with 403
    r_disabled = client.post(
        "/v1/learning/proposals",
        json={
            "kind": "skill",
            "title": "Invoice CSV",
            "body_ref": "skills/invoice-csv",
        },
    )
    assert r_disabled.status_code == 403

    # Enable consent -> create proposal succeeds
    r_enable = client.put(
        "/v1/learning/consent",
        json={"enabled": True, "allow_skills": True},
    )
    assert r_enable.status_code == 200
    assert r_enable.json()["enabled"] is True

    r_create = client.post(
        "/v1/learning/proposals",
        json={
            "kind": "skill",
            "title": "Invoice CSV",
            "body_ref": "skills/invoice-csv",
            "eval_delta": 0.12,
        },
    )
    assert r_create.status_code == 200
    prop_id = r_create.json()["proposal_id"]

    # IDOR check: user_b cannot list, decide, or delete user_a's proposal
    current_user["user"] = AuthenticatedUser(id="user_b", email="b@test", name="B")
    assert client.get("/v1/learning/proposals").json()["proposals"] == []
    assert (
        client.post(
            f"/v1/learning/proposals/{prop_id}/decide",
            json={"action": "approve"},
        ).status_code
        == 404
    )
    assert client.delete(f"/v1/learning/{prop_id}").status_code == 404

    # Switch back to user_a and disable consent -> stops proposals immediately
    current_user["user"] = AuthenticatedUser(id="user_a", email="a@test", name="A")
    r_off = client.put("/v1/learning/consent", json={"enabled": False})
    assert r_off.status_code == 200
    assert r_off.json()["enabled"] is False

    r_after = client.post(
        "/v1/learning/proposals",
        json={
            "kind": "lesson",
            "title": "Should fail",
            "body_ref": "lessons/x",
        },
    )
    assert r_after.status_code == 403
