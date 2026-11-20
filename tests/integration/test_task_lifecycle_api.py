"""Integration tests for full task lifecycle across API, queue, worker, and SSE.

Callers: Pytest B20 integration suite (`pytest tests/integration/`).
Constraints: Offline via create_app + aiosqlite + FakeRedis + MockProvider (< 250 LOC).
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, cast

import fakeredis.aioredis as fakeredis_async
import httpx
import pytest
from fastapi import FastAPI

from apps.api.app_factory import create_app
from apps.api.deps import AuthenticatedUser, get_current_user
from apps.worker.consumer import TaskConsumer
from apps.worker.queue.dead_letter import DeadLetterQueue
from apps.worker.queue.idempotency_store import IdempotencyStore
from apps.worker.queue.redis_streams import RedisStreamConsumer
from apps.worker.runner import TaskRunner
from apps.worker.runtime_factory import RuntimeFactory
from apps.worker.task_lock import TaskLockManager
from packages.config.settings import Settings
from packages.db.base import Base
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.unit_of_work import UnitOfWork
from packages.llm.providers.mock import MockProvider
from tests.fixtures.factories import make_user_model, persist_model


@asynccontextmanager
async def _noop_lifespan(_app: FastAPI) -> AsyncIterator[None]:
    yield


def _uow_factory(factory: Any) -> Any:
    return lambda: UnitOfWork(session_factory=factory, autocommit=True)


class _NoEvalRedis:
    """FakeRedis adapter omitting Lua eval so TaskLockManager uses GET/DEL."""

    eval = None

    def __init__(self, inner: Any) -> None:
        self._inner = inner

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)


def _parse_sse_frames(body: str) -> list[dict[str, str]]:
    frames: list[dict[str, str]] = []
    for chunk in body.strip().split("\n\n"):
        if not chunk.strip() or chunk.lstrip().startswith(":"):
            continue
        frame: dict[str, str] = {}
        for line in chunk.splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                frame[k.strip()] = v.strip()
        if frame:
            frames.append(frame)
    return frames


def _build_app(
    settings: Settings, session_factory: Any, redis: Any, user: Any
) -> FastAPI:
    app = create_app(
        settings=settings, lifespan=_noop_lifespan, include_rate_limit=False
    )
    app.state.session_factory = session_factory
    app.state.redis = redis
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id=user.id, email=user.email, name=user.name, plan_id="pro"
    )
    return app


def _build_consumer(
    settings: Settings,
    redis: Any,
    uow_factory: Any,
    ws_dir: Path,
    reply: str,
    consumer_name: str,
) -> TaskConsumer:
    runner = TaskRunner(
        runtime_factory=RuntimeFactory(
            settings=settings,
            llm_provider=MockProvider([reply]),
            redis_client=redis,
            uow_factory=uow_factory,
            workspace_base_dir=ws_dir,
        ),
        uow_factory=uow_factory,
        task_lock=TaskLockManager(cast(Any, _NoEvalRedis(redis))),
        redis_client=redis,
    )
    stream = RedisStreamConsumer(cast(Any, redis), consumer_name=consumer_name)
    return TaskConsumer(
        stream_consumer=stream,
        dlq=DeadLetterQueue(cast(Any, redis)),
        idempotency=IdempotencyStore(cast(Any, redis)),
        handler=runner.handle,
        claim_idle_ms=-1,
        block_ms=10,
    )


async def _setup_env(
    db_path: Path, user_id: str, email: str, settings: Settings
) -> tuple[Any, Any, Any, Any]:
    engine = create_db_engine(f"sqlite+aiosqlite:///{db_path}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = create_session_factory(engine)
    redis = fakeredis_async.FakeRedis(decode_responses=True)
    uow_factory = _uow_factory(session_factory)
    async with uow_factory() as uow:
        user = make_user_model(id=user_id, email=email, plan_id="pro")
        await persist_model(uow.session, user)
    app = _build_app(settings, session_factory, redis, user)
    return engine, redis, uow_factory, app


@pytest.mark.asyncio
async def test_task_create_worker_execute_detail_and_sse_lifecycle(
    tmp_path: Path, test_settings: Settings
) -> None:
    engine, redis, uow_factory, app = await _setup_env(
        tmp_path / "life.db", "01ARZ3NDEKTSV4RRFFQ69G5FA1", "l@e.com", test_settings
    )
    try:
        tx = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=tx, base_url="http://test") as client:
            create_resp = await client.post(
                "/v1/tasks",
                json={"prompt": "Summarize weekly metrics", "mode": "fast"},
                headers={"Idempotency-Key": "life-create-1"},
            )
            assert create_resp.status_code == 201
            task_id = create_resp.json()["id"]
            assert create_resp.json()["status"] == "queued"

            consumer = _build_consumer(
                test_settings, redis, uow_factory, tmp_path / "ws", "Done.", "wk-life"
            )
            batch = await consumer.run_until_idle(max_cycles=5, reclaim_stale=False)
            assert batch.processed == 1
            assert batch.errors == []

            detail_resp = await client.get(f"/v1/tasks/{task_id}")
            assert detail_resp.status_code == 200
            assert detail_resp.json()["status"] == "done"

            sse_resp = await client.get(f"/v1/tasks/{task_id}/events")
            assert sse_resp.status_code == 200
            event_types = [f["event"] for f in _parse_sse_frames(sse_resp.text)]
            assert "task_started" in event_types
            assert event_types[-1] == "task_done"
    finally:
        await redis.aclose()
        await close_engine(engine)


@pytest.mark.asyncio
async def test_task_create_cancel_api_propagates_to_worker_and_sse(
    tmp_path: Path, test_settings: Settings
) -> None:
    engine, redis, uow_factory, app = await _setup_env(
        tmp_path / "cancel.db", "01ARZ3NDEKTSV4RRFFQ69G5FA2", "c@e.com", test_settings
    )
    try:
        tx = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=tx, base_url="http://test") as client:
            created = await client.post(
                "/v1/tasks", json={"prompt": "Long job", "mode": "fast"}
            )
            assert created.status_code == 201
            task_id = created.json()["id"]

            cancelled = await client.post(f"/v1/tasks/{task_id}/cancel")
            assert cancelled.status_code == 200
            assert cancelled.json()["status"] == "cancelled"

            consumer = _build_consumer(
                test_settings, redis, uow_factory, tmp_path / "wsc", "Skip.", "wk-c"
            )
            batch = await consumer.run_until_idle(max_cycles=5, reclaim_stale=False)
            assert batch.processed == 2
            assert batch.errors == []

            sse_resp = await client.get(f"/v1/tasks/{task_id}/events")
            assert sse_resp.status_code == 200
            frames = _parse_sse_frames(sse_resp.text)
            assert frames[-1]["event"] == "task_cancelled"
            assert json.loads(frames[-1]["data"])["task_id"] == task_id
    finally:
        await redis.aclose()
        await close_engine(engine)
