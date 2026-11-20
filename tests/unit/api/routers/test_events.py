"""Unit tests for apps.api.routers.events SSE streaming and Last-Event-ID."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Callable
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from apps.api.deps import AuthenticatedUser, get_current_user, get_redis, get_uow
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.events import router as events_router
from packages.contracts.events.base import EventType
from packages.contracts.task import TaskStatus
from packages.db import Base
from packages.db.models.user import UserModel
from packages.db.unit_of_work import UnitOfWork


def _parse_sse_frames(body: str) -> list[tuple[str, str, dict[str, Any]]]:
    """Parse raw SSE text into ``(id, event_name, json_data)`` tuples."""
    parsed: list[tuple[str, str, dict[str, Any]]] = []
    for block in body.strip().split("\n\n"):
        if not block or block.startswith(":"):
            continue
        ev_id, ev_name, data_str = "", "", ""
        for line in block.splitlines():
            if line.startswith("id: "):
                ev_id = line[4:]
            elif line.startswith("event: "):
                ev_name = line[7:]
            elif line.startswith("data: "):
                data_str = line[6:]
        if ev_id and data_str:
            parsed.append((ev_id, ev_name, json.loads(data_str)))
    return parsed


@pytest.fixture
async def events_ctx(fake_redis: Any) -> AsyncIterator[dict[str, Any]]:
    """Provide isolated SSE test app with SQLite and seeded task events."""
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

    async with UnitOfWork(session_factory=factory) as uow:
        task = await uow.tasks.create(
            user_id=owner.id,
            title="Stream Demo",
            prompt="Run SSE",
            status=TaskStatus.done,
        )
        task.finished_at = datetime.now(UTC)
        await uow.events.append(
            task_id=str(task.id),
            event_type=EventType.task_started,
            payload={"sandbox_id": "sbx_1"},
        )
        await uow.events.append(
            task_id=str(task.id),
            event_type=EventType.thought,
            payload={"delta": "Working", "final": True},
        )
        await uow.events.append(
            task_id=str(task.id),
            event_type=EventType.task_done,
            payload={"summary": "All done"},
        )
        task_id = str(task.id)

    active_user: list[AuthenticatedUser] = [owner]
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(events_router)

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
            "task_id": task_id,
            "other": other,
            "active_user": active_user,
        }
    finally:
        await engine.dispose()


async def test_sse_stream_closes_on_terminal_and_resumes_from_last_event_id(
    events_ctx: dict[str, Any],
    async_client_factory: Callable[[Any], Any],
) -> None:
    """SSE emits full backlog without duplicates, closes on done, and resumes."""
    app, task_id = events_ctx["app"], events_ctx["task_id"]
    async with async_client_factory(app) as client:
        full_res = await client.get(f"/v1/tasks/{task_id}/events")
        assert full_res.status_code == 200
        assert full_res.headers["content-type"].startswith("text/event-stream")
        assert full_res.headers["cache-control"] == "no-cache"
        assert full_res.headers["x-accel-buffering"] == "no"

        full_frames = _parse_sse_frames(full_res.text)
        assert [int(eid) for eid, _, _ in full_frames] == [1, 2, 3]
        assert [name for _, name, _ in full_frames] == [
            "task_started",
            "thought",
            "task_done",
        ]

        resumed_res = await client.get(
            f"/v1/tasks/{task_id}/events",
            headers={"Last-Event-ID": "1"},
        )
        assert resumed_res.status_code == 200
        resumed_frames = _parse_sse_frames(resumed_res.text)
        assert [int(eid) for eid, _, _ in resumed_frames] == [2, 3]


async def test_sse_rejects_foreign_task_and_invalid_last_event_id(
    events_ctx: dict[str, Any],
    async_client_factory: Callable[[Any], Any],
) -> None:
    """Non-owners get 404; malformed Last-Event-ID returns 422 VALIDATION_ERROR."""
    app, task_id = events_ctx["app"], events_ctx["task_id"]
    async with async_client_factory(app) as client:
        bad_hdr = await client.get(
            f"/v1/tasks/{task_id}/events",
            headers={"Last-Event-ID": "not-an-int"},
        )
        assert bad_hdr.status_code == 422
        assert bad_hdr.json()["code"] == "VALIDATION_ERROR"

        events_ctx["active_user"][0] = events_ctx["other"]
        foreign = await client.get(f"/v1/tasks/{task_id}/events")
        assert foreign.status_code == 404
        assert foreign.json()["code"] == "NOT_FOUND_TASK"
