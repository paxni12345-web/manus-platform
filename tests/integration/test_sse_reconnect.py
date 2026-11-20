"""Integration tests for SSE reconnect via Last-Event-ID without gaps or duplicates.

Callers: Pytest B20 integration suite (`pytest tests/integration/`).
Constraints: Exercises FastAPI SSE router + EventStreamService + SQLite EventRepo.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import fakeredis.aioredis as fakeredis_async
import httpx
import pytest
from fastapi import FastAPI

from apps.api.app_factory import create_app
from apps.api.deps import AuthenticatedUser, get_current_user
from packages.config.settings import Settings
from packages.contracts.events.base import EventType
from packages.db.base import Base
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.unit_of_work import UnitOfWork
from tests.fixtures.factories import make_task_model, make_user_model, persist_model


@asynccontextmanager
async def _noop_lifespan(_app: FastAPI) -> AsyncIterator[None]:
    yield


def _uow_factory(factory: Any) -> Any:
    return lambda: UnitOfWork(session_factory=factory, autocommit=True)


def _decode_sse(body: str) -> list[tuple[int, str, dict[str, Any]]]:
    parsed: list[tuple[int, str, dict[str, Any]]] = []
    for chunk in body.strip().split("\n\n"):
        if not chunk.strip() or chunk.lstrip().startswith(":"):
            continue
        seq: int | None = None
        etype = ""
        payload: dict[str, Any] = {}
        for line in chunk.splitlines():
            if line.startswith("id:"):
                seq = int(line.split(":", 1)[1].strip())
            elif line.startswith("event:"):
                etype = line.split(":", 1)[1].strip()
            elif line.startswith("data:"):
                payload = json.loads(line.split(":", 1)[1].strip())
        if seq is not None:
            parsed.append((seq, etype, payload))
    return parsed


@pytest.mark.asyncio
async def test_sse_reconnect_with_last_event_id_resumes_gaplessly(
    tmp_path: Path,
    test_settings: Settings,
) -> None:
    db_file = tmp_path / "sse_reconnect.db"
    engine = create_db_engine(f"sqlite+aiosqlite:///{db_file}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = create_session_factory(engine)
    redis = fakeredis_async.FakeRedis(decode_responses=True)
    uow_factory = _uow_factory(session_factory)

    try:
        async with uow_factory() as uow:
            user = make_user_model(
                id="01ARZ3NDEKTSV4RRFFQ69G5FC1",
                email="sse@example.com",
                plan_id="pro",
            )
            await persist_model(uow.session, user)
            task = make_task_model(
                id="01ARZ3NDEKTSV4RRFFQ69G5FC2",
                user_id=user.id,
                status="running",
            )
            await persist_model(uow.session, task)
            await uow.events.append(
                task_id=task.id,
                event_type=EventType.task_started,
                payload={"mode": "fast"},
            )
            await uow.events.append(
                task_id=task.id,
                event_type=EventType.thought,
                payload={"delta": None, "full": "step 1"},
            )
            await uow.events.append(
                task_id=task.id,
                event_type=EventType.thought,
                payload={"delta": None, "full": "step 2"},
            )
            await uow.events.append(
                task_id=task.id,
                event_type=EventType.task_done,
                payload={"summary": "all done", "deliverables": [], "assumptions": []},
            )
            task_id = task.id

        app = create_app(
            settings=test_settings,
            lifespan=_noop_lifespan,
            include_rate_limit=False,
        )
        app.state.session_factory = session_factory
        app.state.redis = redis
        app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
            id=user.id, email=user.email, name=user.name, plan_id="pro"
        )

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://testserver"
        ) as client:
            full_resp = await client.get(f"/v1/tasks/{task_id}/events")
            assert full_resp.status_code == 200
            full_frames = _decode_sse(full_resp.text)
            assert [seq for seq, _t, _p in full_frames] == [1, 2, 3, 4]

            # Reconnect with Last-Event-ID header: receives only 3 & 4 (no duplicates).
            header_resp = await client.get(
                f"/v1/tasks/{task_id}/events",
                headers={"Last-Event-ID": "2"},
            )
            assert header_resp.status_code == 200
            header_frames = _decode_sse(header_resp.text)
            assert [seq for seq, _t, _p in header_frames] == [3, 4]
            assert [etype for _s, etype, _p in header_frames] == [
                "thought",
                "task_done",
            ]

            # Query fallback ?last_event_id=3 resumes with only terminal event 4.
            query_resp = await client.get(f"/v1/tasks/{task_id}/events?last_event_id=3")
            assert query_resp.status_code == 200
            query_frames = _decode_sse(query_resp.text)
            assert [seq for seq, _t, _p in query_frames] == [4]

            # Invalid Last-Event-ID header returns structured 422 validation error.
            bad_resp = await client.get(
                f"/v1/tasks/{task_id}/events",
                headers={"Last-Event-ID": "-1"},
            )
            assert bad_resp.status_code == 422
    finally:
        await redis.aclose()
        await close_engine(engine)
