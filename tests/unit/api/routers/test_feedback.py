"""Unit tests for apps/api/routers/feedback.py."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.feedback import router


def test_feedback_router_submit_and_list() -> None:
    """Submits task feedback and lists it back by task_id."""
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id="u1", email="u1@test", name="U1"
    )
    client = TestClient(app)

    sub = client.post(
        "/v1/feedback",
        json={"task_id": "t1", "rating": "up", "comment": "Great Thai report"},
    )
    assert sub.status_code == 200
    items = client.get("/v1/feedback/t1").json()["items"]
    assert len(items) == 1 and items[0]["rating"] == "up"
