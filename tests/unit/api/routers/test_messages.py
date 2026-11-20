"""Unit tests for apps.api.routers.messages follow-ups and approvals."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from apps.api.deps import AuthenticatedUser, get_current_user, get_redis, get_uow
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.messages import router as messages_router
from apps.api.services.task_queue_publisher import DEFAULT_STREAM_KEY
from packages.contracts.events.base import EventType
from packages.contracts.task import TaskStatus
from packages.db import Base
from packages.db.models.user import UserModel
from packages.db.unit_of_work import UnitOfWork


@pytest.fixture
async def msg_ctx(fake_redis: Any) -> AsyncIterator[dict[str, Any]]:
    """Create isolated messages router test app with SQLite and FakeRedis."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    owner = AuthenticatedUser(
        id="usr_01OWNER0000000000000001",
        email="owner@example.com",
        name="Owner",
    )
    other = AuthenticatedUser(
        id="usr_01OTHER0000000000000002",
        email="other@example.com",
        name="Other",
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
    app.include_router(messages_router)

    async def _uow_override() -> AsyncIterator[UnitOfWork]:
        async with UnitOfWork(session_factory=factory) as uow:
            yield uow

    async def _redis_override() -> Any:
        return fake_redis

    app.dependency_overrides[get_uow] = _uow_override
    app.dependency_overrides[get_redis] = _redis_override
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


async def test_reply_to_ask_user_wakes_waiting_task_and_enqueues_resume(
    msg_ctx: dict[str, Any],
    async_client_factory: Callable[[Any], Any],
) -> None:
    """Replying to waiting_user moves task -> queued and publishes task.resume."""
    app, factory, redis = msg_ctx["app"], msg_ctx["factory"], msg_ctx["redis"]
    owner_id = msg_ctx["owner"].id
    async with UnitOfWork(session_factory=factory) as uow:
        task = await uow.tasks.create(
            user_id=owner_id,
            title="Need input",
            prompt="Ask me format",
            status=TaskStatus.waiting_user,
        )
        task_id = str(task.id)

    async with async_client_factory(app) as client:
        res = await client.post(
            f"/v1/tasks/{task_id}/messages",
            json={"content": "Export as Markdown please."},
        )
    assert res.status_code == 200
    assert res.json() == {"ok": True}

    async with UnitOfWork(session_factory=factory, autocommit=False) as check_uow:
        refreshed = await check_uow.tasks.get(task_id)
        msgs = await check_uow.messages.list_for_task(task_id)
        evs = await check_uow.events.list_since(task_id)
        assert refreshed is not None
        assert refreshed.status == TaskStatus.queued.value
        assert [m.content for m in msgs] == ["Export as Markdown please."]
        assert [e.type for e in evs] == [EventType.user_message.value]

    stream_entries = await redis.xrange(DEFAULT_STREAM_KEY)
    assert len(stream_entries) == 1
    assert "task.resume" in stream_entries[0][1]["envelope"]


async def test_approval_resolution_and_cross_task_idor_guard(
    msg_ctx: dict[str, Any],
    async_client_factory: Callable[[Any], Any],
) -> None:
    """Owner resolves own task approval; foreign approval ID is rejected 404."""
    app, factory = msg_ctx["app"], msg_ctx["factory"]
    owner_id = msg_ctx["owner"].id
    async with UnitOfWork(session_factory=factory) as uow:
        t1 = await uow.tasks.create(
            user_id=owner_id,
            title="Task One",
            prompt="Deploy",
            status=TaskStatus.waiting_user,
        )
        t2 = await uow.tasks.create(
            user_id=msg_ctx["other"].id,
            title="Other Task",
            prompt="Other",
            status=TaskStatus.waiting_user,
        )
        own_ap = await uow.approvals.create(
            task_id=str(t1.id),
            action="deploy_site",
            expires_at=datetime.now(UTC) + timedelta(minutes=10),
        )
        foreign_ap = await uow.approvals.create(
            task_id=str(t2.id),
            action="deploy_site",
            expires_at=datetime.now(UTC) + timedelta(minutes=10),
        )
        t1_id, own_ap_id, foreign_ap_id = str(t1.id), str(own_ap.id), str(foreign_ap.id)

    async with async_client_factory(app) as client:
        idor_res = await client.post(
            f"/v1/tasks/{t1_id}/messages",
            json={"content": "Spoof", "approval_id": foreign_ap_id, "approved": True},
        )
        assert idor_res.status_code == 404

        ok_res = await client.post(
            f"/v1/tasks/{t1_id}/messages",
            json={"content": "Approved", "approval_id": own_ap_id, "approved": True},
        )
        assert ok_res.status_code == 200

    async with UnitOfWork(session_factory=factory, autocommit=False) as check_uow:
        resolved = await check_uow.approvals.get(own_ap_id)
        untouched = await check_uow.approvals.get(foreign_ap_id)
        assert resolved is not None and resolved.status == "approved"
        assert untouched is not None and untouched.status == "pending"


async def test_rejects_terminal_task_message_with_409(
    msg_ctx: dict[str, Any],
    async_client_factory: Callable[[Any], Any],
) -> None:
    """Posting a message to a completed task fails with 409 INVALID_TRANSITION."""
    app, factory = msg_ctx["app"], msg_ctx["factory"]
    async with UnitOfWork(session_factory=factory) as uow:
        done_task = await uow.tasks.create(
            user_id=msg_ctx["owner"].id,
            title="Done",
            prompt="Done",
            status=TaskStatus.done,
        )
        task_id = str(done_task.id)

    async with async_client_factory(app) as client:
        res = await client.post(
            f"/v1/tasks/{task_id}/messages",
            json={"content": "Too late"},
        )
    assert res.status_code == 409
    assert res.json()["code"] == "INVALID_TRANSITION"
