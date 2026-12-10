"""Unit tests for `apps.api.routers.webhook_endpoints`."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user, get_uow
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.webhook_endpoints import router
from packages.contracts.common import new_ulid
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.unit_of_work import UnitOfWork


@pytest.mark.asyncio
async def test_webhook_endpoints_router_ssrf_and_secret_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "packages.security.ssrf_guard.default_dns_resolver",
        lambda host, port: ("93.184.216.34",),
    )
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        uid = new_ulid()
        app = FastAPI()
        register_exception_handlers(app)
        app.include_router(router)
        app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
            id=uid, email="wh@example.com", name="WH"
        )

        async def _uow() -> AsyncIterator[Any]:
            async with UnitOfWork(factory) as uow:
                yield uow

        app.dependency_overrides[get_uow] = _uow
        client = TestClient(app)

        assert (
            client.post(
                "/v1/webhooks/endpoints",
                json={"url": "http://example.com/hook", "events": ["task.done"]},
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/v1/webhooks/endpoints",
                json={"url": "https://127.0.0.1/hook", "events": ["task.done"]},
            ).status_code
            == 403
        )

        created = client.post(
            "/v1/webhooks/endpoints",
            json={"url": "https://hooks.example.com/ok", "events": ["task.done"]},
        )
        assert created.status_code == 200
        body = created.json()
        assert body["secret"].startswith("whsec_")

        listed = client.get("/v1/webhooks/endpoints").json()["items"]
        assert len(listed) == 1
        assert "secret" not in listed[0]

        test_resp = client.post(f"/v1/webhooks/endpoints/{body['id']}/test")
        assert test_resp.status_code == 200

        web_created = client.post(
            "/v1/webhooks",
            json={"url": "https://hooks.example.com/web", "events": ["task.failed"]},
        )
        assert web_created.status_code == 200
        assert web_created.json()["active"] is True
        web_list = client.get("/v1/webhooks")
        assert web_list.status_code == 200
        assert len(web_list.json()) == 2
        assert (
            client.delete(f"/v1/webhooks/{web_created.json()['id']}").json()["deleted"]
            is True
        )
    finally:
        await close_engine(engine)
