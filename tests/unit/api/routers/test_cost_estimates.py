"""Unit tests for apps/api/routers/cost_estimates.py."""

from __future__ import annotations

from decimal import Decimal

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.cost_estimates import router


def _make_app(user_id: str) -> FastAPI:
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id=user_id, email=f"{user_id}@test", name=user_id
    )
    return app


def test_estimate_endpoint_creates_no_task() -> None:
    """POST /v1/tasks/estimate returns forecast and creates no task."""
    app = _make_app("u1")
    app.state.tasks_store = {}
    client = TestClient(app)

    resp = client.post(
        "/v1/tasks/estimate",
        json={
            "prompt": "Research AI market trends",
            "steps": [
                {"kind": "browser", "label": "web_search", "units": 3},
                {"kind": "llm", "label": "synthesize", "units": 2},
            ],
            "risk_factors": ["slow_web"],
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["task_created"] is False
    assert data["estimate"]["task_id"] is None
    assert Decimal(data["estimate"]["min_usd"]) <= Decimal(
        data["estimate"]["likely_usd"]
    )
    assert Decimal(data["estimate"]["likely_usd"]) <= Decimal(
        data["estimate"]["max_usd"]
    )
    assert app.state.tasks_store == {}


def test_get_task_cost_enforces_idor() -> None:
    """GET /v1/tasks/{id}/cost returns 404 for another user's task."""
    app = _make_app("u1")
    app.state.cost_estimates_store = {
        "task-1": {
            "user_id": "u1",
            "min_usd": "0.10",
            "likely_usd": "0.20",
            "max_usd": "0.35",
            "actual_usd": "0.22",
            "drivers": [
                {"category": "browser", "label": "Web", "estimated_usd": "0.12"},
                {"category": "llm", "label": "LLM", "estimated_usd": "0.08"},
            ],
        }
    }
    owner_client = TestClient(app)
    ok = owner_client.get("/v1/tasks/task-1/cost")
    assert ok.status_code == 200
    assert ok.json()["variance_usd"] == "0.02"

    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id="u2", email="u2@test", name="u2"
    )
    other_client = TestClient(app)
    denied = other_client.get("/v1/tasks/task-1/cost")
    assert denied.status_code == 404
