"""Unit tests for `apps.api.routers.notifications`."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user, get_uow
from apps.api.routers.notifications import router
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.repositories.notification_repo import NotificationRepository
from packages.db.repositories.user_repo import UserRepository
from packages.db.unit_of_work import UnitOfWork


@pytest.mark.asyncio
async def test_notifications_router_list_mark_read_and_prefs() -> None:
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        async with factory() as seed_sess:
            u = await UserRepository(seed_sess).upsert_from_oauth(
                provider="google",
                subject="n-1",
                email="n1@example.com",
                name="N1",
            )
            await NotificationRepository(seed_sess).enqueue(
                user_id=u.id,
                channel="in_app",
                template="task_done",
                payload={"task_id": "t1"},
                dedupe_key="d1",
            )
            await seed_sess.commit()

        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
            id=u.id, email=u.email, name=u.name
        )

        async def _uow() -> AsyncIterator[Any]:
            async with UnitOfWork(factory) as uow:
                yield uow

        app.dependency_overrides[get_uow] = _uow
        client = TestClient(app)

        listed = client.get("/v1/notifications").json()
        assert len(listed["items"]) == 1

        read_resp = client.post(
            "/v1/notifications/read", json={"notification_id": listed["items"][0]["id"]}
        )
        assert read_resp.json()["updated"] == 1
        assert client.get("/v1/notifications").json()["items"] == []

        put_resp = client.put(
            "/v1/notifications/preferences",
            json={"matrix": {"task_done": {"email": False}}},
        )
        assert put_resp.json()["matrix"]["task_done"]["email"] is False

        patch_resp = client.patch(
            "/v1/notifications/preferences",
            json={"in_app": True, "email_digest": True},
        )
        assert patch_resp.status_code == 200
        assert patch_resp.json()["email_digest"] is True

        assert client.post("/v1/notifications/read-all").status_code == 200
        assert (
            client.post(
                "/v1/notifications/push-token",
                json={"token": "ExponentPushToken[abc]", "platform": "ios"},
            ).json()["ok"]
            is True
        )
    finally:
        await close_engine(engine)
