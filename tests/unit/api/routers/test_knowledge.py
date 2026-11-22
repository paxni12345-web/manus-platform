"""Unit tests for apps/api/routers/knowledge.py."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.knowledge import router


def test_knowledge_router_documents_crud() -> None:
    """Registers, lists, and deletes user knowledge documents."""
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id="u1", email="u1@test", name="U1"
    )
    client = TestClient(app)

    created = client.post(
        "/v1/knowledge/documents",
        json={"filename": "handbook.pdf", "size_bytes": 1024},
    )
    assert created.status_code == 200
    did = created.json()["id"]
    assert len(client.get("/v1/knowledge/documents").json()["documents"]) == 1
    assert client.delete(f"/v1/knowledge/documents/{did}").json()["deleted"] is True
