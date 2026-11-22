"""Unit tests for apps/api/routers/templates.py."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.templates import router
from apps.api.services.template_service import TemplateService, TemplateSpec


def test_templates_router_lists_and_instantiates() -> None:
    """Lists registered templates and instantiates with validated variables."""
    svc = TemplateService()
    svc.register(
        TemplateSpec(
            id="t1",
            name="Summary",
            category="research",
            prompt_template="Summarize {{topic}}",
            variables=("topic",),
        )
    )
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.state.template_service = svc
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id="u1", email="u1@test", name="U1"
    )
    client = TestClient(app)

    assert len(client.get("/v1/templates").json()["templates"]) == 1
    res = client.post(
        "/v1/templates/t1/instantiate", json={"variables": {"topic": "AI"}}
    )
    assert res.status_code == 200 and res.json()["prompt"] == "Summarize AI"
