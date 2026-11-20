"""Unit tests for apps.api.routers.replay timeline and seq ordering."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

from fastapi import FastAPI

from apps.api.deps import AuthenticatedUser, get_current_user, get_uow
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.replay import router as replay_router
from packages.contracts.events.base import EventType


def _build_replay_app(
    uow: Any,
    user: AuthenticatedUser,
) -> FastAPI:
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(replay_router)

    async def _uow_override() -> AsyncIterator[Any]:
        yield uow

    app.dependency_overrides[get_uow] = _uow_override
    app.dependency_overrides[get_current_user] = lambda: user
    return app


async def test_get_replay_returns_seq_ordered_timeline_and_frames(
    async_client_factory: Callable[[Any], Any],
) -> None:
    """GET /v1/tasks/{id}/replay orders events by seq and includes frames/files."""
    owner = AuthenticatedUser(
        id="usr_01OWNER0000000000000001",
        email="owner@example.com",
        name="Owner",
    )
    task_id = "tsk_01REPLAY00000000000001"
    task_row = SimpleNamespace(
        id=task_id,
        user_id=owner.id,
        title="Replay Route",
        mode="deep",
        status="done",
        spent_usd="0.25",
        created_at=datetime(2026, 1, 1, 0, 0, 0, tzinfo=UTC),
        finished_at=datetime(2026, 1, 1, 0, 2, 0, tzinfo=UTC),
    )
    unsorted_rows = [
        SimpleNamespace(
            id="evt_0103",
            task_id=task_id,
            seq=3,
            type=EventType.task_done.value,
            payload={"summary": "Complete"},
            created_at=datetime(2026, 1, 1, 0, 0, 3, tzinfo=UTC),
        ),
        SimpleNamespace(
            id="evt_0101",
            task_id=task_id,
            seq=1,
            type=EventType.task_started.value,
            payload={"sandbox_id": "sbx_1"},
            created_at=datetime(2026, 1, 1, 0, 0, 1, tzinfo=UTC),
        ),
        SimpleNamespace(
            id="evt_0102",
            task_id=task_id,
            seq=2,
            type=EventType.browser_frame.value,
            payload={"image_ref": "s3://frames/2.png", "url": "https://ex.test"},
            created_at=datetime(2026, 1, 1, 0, 0, 2, tzinfo=UTC),
        ),
    ]

    class _Tasks:
        async def get_for_user(self, tid: str, uid: str) -> Any:
            return task_row if tid == task_id and uid == owner.id else None

    class _Events:
        async def list_since(
            self, tid: str, since_seq: int = 0, limit: int = 200
        ) -> list[Any]:
            _ = tid, limit
            return [r for r in unsorted_rows if r.seq > since_seq]

    class _Files:
        async def list_by_task(
            self, tid: str, *, latest_only: bool = True
        ) -> list[Any]:
            _ = tid, latest_only
            return [
                SimpleNamespace(
                    id="fil_01TEST0000000000000001",
                    task_id=task_id,
                    path="out.csv",
                    mime="text/csv",
                    size=42,
                    storage_key=f"tasks/{task_id}/out.csv",
                    is_deliverable=True,
                )
            ]

    app = _build_replay_app(
        SimpleNamespace(tasks=_Tasks(), events=_Events(), files=_Files()),
        owner,
    )
    async with async_client_factory(app) as client:
        res = await client.get(f"/v1/tasks/{task_id}/replay")
        assert res.status_code == 200
        body = res.json()
        assert [ev["seq"] for ev in body["events"]] == [1, 2, 3]
        assert [fr["seq"] for fr in body["frames"]] == [2]
        assert body["files"][0]["path"] == "out.csv"

        filtered = await client.get(f"/v1/tasks/{task_id}/replay?since_seq=2")
        assert filtered.status_code == 200
        assert [ev["seq"] for ev in filtered.json()["events"]] == [3]


async def test_get_replay_denies_other_user_with_404(
    async_client_factory: Callable[[Any], Any],
) -> None:
    """Replay endpoint returns 404 when task is missing or owned by another user."""
    other = AuthenticatedUser(
        id="usr_01OTHER0000000000000002",
        email="other@example.com",
        name="Other",
    )

    class _EmptyTasks:
        async def get_for_user(self, tid: str, uid: str) -> Any:
            _ = tid, uid
            return None

    app = _build_replay_app(SimpleNamespace(tasks=_EmptyTasks()), other)
    async with async_client_factory(app) as client:
        res = await client.get("/v1/tasks/tsk_01REPLAY00000000000001/replay")
    assert res.status_code == 404
    assert res.json()["code"] == "NOT_FOUND_TASK"
