"""Unit tests for `apps.api.routers.privacy`."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user, get_uow
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.privacy import router
from packages.contracts.common import new_ulid
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.unit_of_work import UnitOfWork


@pytest.mark.asyncio
async def test_privacy_router_export_delete_and_list() -> None:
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
            id=uid, email="p@example.com", name="Privacy User"
        )

        async def _uow() -> AsyncIterator[Any]:
            async with UnitOfWork(factory) as uow:
                yield uow

        app.dependency_overrides[get_uow] = _uow
        client = TestClient(app)

        assert client.post("/v1/privacy/export").status_code == 200
        assert (
            client.post("/v1/privacy/delete", json={"confirm": False}).status_code
            == 422
        )
        assert (
            client.post("/v1/privacy/delete", json={"confirm": True}).status_code == 200
        )
        assert len(client.get("/v1/privacy/requests").json()["items"]) == 2
    finally:
        await close_engine(engine)
