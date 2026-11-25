"""Unit tests for apps/api/routers/render_jobs.py (402 insufficient credit)."""

from __future__ import annotations

from decimal import Decimal

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.render_jobs import RenderJobStore, router


def test_render_jobs_insufficient_credit_returns_402() -> None:
    """Return HTTP 402 when user credit is lower than estimated render cost."""
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    store = RenderJobStore()
    store.credits["user_a"] = Decimal("0.500000")
    app.state.render_job_store = store
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id="user_a", email="a@test", name="A"
    )
    client = TestClient(app)

    r_fail = client.post(
        "/v1/render-jobs",
        json={
            "task_id": "task_1",
            "timeline_spec": {"clips": []},
            "estimated_cost": "2.000000",
        },
    )
    assert r_fail.status_code == 402

    r_ok = client.post(
        "/v1/render-jobs",
        json={
            "task_id": "task_1",
            "timeline_spec": {"clips": []},
            "estimated_cost": "0.250000",
        },
    )
    assert r_ok.status_code == 200
    job_id = r_ok.json()["job_id"]
    assert r_ok.json()["state"] == "queued"

    r_cancel = client.post(f"/v1/render-jobs/{job_id}/cancel")
    assert r_cancel.status_code == 200
    assert r_cancel.json()["state"] == "cancelled"
