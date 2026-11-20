"""Unit tests for apps.api.routers.tasks CRUD, quota, IDOR, and cancel."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from decimal import Decimal
from typing import Any

import pytest
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from apps.api.deps import (
    AuthenticatedUser,
    get_app_settings,
    get_current_user,
    get_redis,
    get_uow,
)
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.tasks import router as tasks_router
from apps.api.services.task_queue_publisher import DEFAULT_STREAM_KEY
from packages.config.settings import Settings
from packages.db import Base
from packages.db.models.user import UserModel
from packages.db.unit_of_work import UnitOfWork


@pytest.fixture
async def task_api_ctx(
    test_settings: Settings,
    fake_redis: Any,
) -> AsyncIterator[dict[str, Any]]:
    """Build isolated tasks test FastAPI app backed by SQLite and FakeRedis."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    owner = AuthenticatedUser(
        id="usr_01OWNER0000000000000001",
        email="owner@example.com",
        name="Owner",
        plan_id="free",
    )
    other = AuthenticatedUser(
        id="usr_01OTHER0000000000000002",
        email="other@example.com",
        name="Other",
        plan_id="free",
    )
    async with factory() as seed:
        seed.add_all(
            [
                UserModel(id=owner.id, email=owner.email, name=owner.name),
                UserModel(id=other.id, email=other.email, name=other.name),
            ]
        )
        await seed.commit()

    active_user: list[AuthenticatedUser] = [owner]
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(tasks_router)

    async def _uow_override() -> AsyncIterator[UnitOfWork]:
        async with UnitOfWork(session_factory=factory) as uow:
            yield uow

    async def _redis_override() -> Any:
        return fake_redis

    app.dependency_overrides[get_uow] = _uow_override
    app.dependency_overrides[get_redis] = _redis_override
    app.dependency_overrides[get_app_settings] = lambda: test_settings
    app.dependency_overrides[get_current_user] = lambda: active_user[0]

    try:
        yield {
            "app": app,
            "factory": factory,
            "redis": fake_redis,
            "owner": owner,
            "other": other,
            "active_user": active_user,
        }
    finally:
        await engine.dispose()


async def test_create_list_get_and_cancel_task_happy_path(
    task_api_ctx: dict[str, Any],
    async_client_factory: Callable[[Any], Any],
) -> None:
    """Owner creates a task, sees Redis enqueue, lists/inspects, and cancels it."""
    app, redis = task_api_ctx["app"], task_api_ctx["redis"]
    async with async_client_factory(app) as client:
        create_res = await client.post(
            "/v1/tasks",
            json={"prompt": "Build financial summary", "mode": "fast"},
        )
        assert create_res.status_code == 201
        created = create_res.json()
        task_id = created["id"]
        assert created["status"] == "queued"
        assert await redis.xlen(DEFAULT_STREAM_KEY) == 1

        list_res = await client.get("/v1/tasks")
        assert list_res.status_code == 200
        assert [item["id"] for item in list_res.json()["items"]] == [task_id]

        detail_res = await client.get(f"/v1/tasks/{task_id}")
        assert detail_res.status_code == 200
        assert len(detail_res.json()["messages"]) == 1
        assert detail_res.json()["messages"][0]["content"] == "Build financial summary"

        cancel_res = await client.post(f"/v1/tasks/{task_id}/cancel")
        assert cancel_res.status_code == 200
        assert cancel_res.json() == {"task_id": task_id, "status": "cancelled"}
        assert await redis.xlen(DEFAULT_STREAM_KEY) == 2


async def test_other_user_cannot_access_or_cancel_foreign_task(
    task_api_ctx: dict[str, Any],
    async_client_factory: Callable[[Any], Any],
) -> None:
    """Non-owners receive 404 NOT_FOUND_TASK on detail and cancel endpoints."""
    app = task_api_ctx["app"]
    active_user = task_api_ctx["active_user"]
    async with async_client_factory(app) as client:
        res = await client.post("/v1/tasks", json={"prompt": "Private owner prompt"})
        task_id = res.json()["id"]

        active_user[0] = task_api_ctx["other"]
        foreign_list = await client.get("/v1/tasks")
        assert foreign_list.status_code == 200
        assert foreign_list.json()["items"] == []

        foreign_get = await client.get(f"/v1/tasks/{task_id}")
        assert foreign_get.status_code == 404
        assert foreign_get.json()["code"] == "NOT_FOUND_TASK"

        foreign_cancel = await client.post(f"/v1/tasks/{task_id}/cancel")
        assert foreign_cancel.status_code == 404


async def test_quota_and_concurrency_limits_return_402_and_429(
    task_api_ctx: dict[str, Any],
    async_client_factory: Callable[[Any], Any],
) -> None:
    """Budget overflow returns 402 QUOTA_EXCEEDED; >2 concurrent returns 429."""
    app = task_api_ctx["app"]
    async with async_client_factory(app) as client:
        over_budget = await client.post(
            "/v1/tasks",
            json={
                "prompt": "Too costly",
                "budget": {"max_usd": str(Decimal("6.00")), "max_steps": 40},
            },
        )
        assert over_budget.status_code == 402
        assert over_budget.json()["code"] == "QUOTA_EXCEEDED"

        for idx in range(2):
            ok = await client.post("/v1/tasks", json={"prompt": f"Concurrent {idx}"})
            assert ok.status_code == 201

        third = await client.post("/v1/tasks", json={"prompt": "Concurrent 3rd"})
        assert third.status_code == 429
        assert third.json()["code"] == "QUOTA_CONCURRENT_LIMIT"
