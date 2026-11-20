"""Unit tests for share router: create, read-only public replay, and revocation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from apps.api.deps import (
    AuthenticatedUser,
    get_app_settings,
    get_current_user,
    get_uow,
)
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.share import router
from packages.config.settings import Settings


@dataclass
class FakeTask:
    id: str
    user_id: str
    title: str
    mode: str = "fast"
    status: str = "done"
    spent_usd: Decimal = Decimal("0.150000")
    created_at: datetime = datetime(2026, 11, 15, 10, 0, tzinfo=UTC)
    finished_at: datetime | None = datetime(2026, 11, 15, 10, 5, tzinfo=UTC)
    share_token_hash: str | None = None


@dataclass
class FakeEvent:
    id: str
    task_id: str
    seq: int
    type: str
    payload: dict[str, Any]
    created_at: datetime = datetime(2026, 11, 15, 10, 1, tzinfo=UTC)


@dataclass
class FakeFile:
    id: str
    task_id: str
    path: str
    mime: str = "text/markdown"
    size: int = 128
    storage_key: str = "tasks/tsk_1/report.md"
    is_deliverable: bool = True


class StubShareUoW:
    def __init__(self, task: FakeTask) -> None:
        self._task = task
        self.tasks = self
        self.events = self
        self.files = self

    async def get_for_user(self, task_id: str, user_id: str) -> FakeTask | None:
        if self._task.id == task_id and self._task.user_id == user_id:
            return self._task
        return None

    async def set_share_token_hash(self, task_id: str, token_hash: str | None) -> bool:
        if self._task.id != task_id:
            return False
        self._task.share_token_hash = token_hash
        return True

    async def get_by_share_token_hash(self, token_hash: str) -> FakeTask | None:
        if self._task.share_token_hash and self._task.share_token_hash == token_hash:
            return self._task
        return None

    async def list_since(
        self, task_id: str, since_seq: int = 0, limit: int = 500
    ) -> list[FakeEvent]:
        _ = (since_seq, limit)
        if task_id != self._task.id:
            return []
        return [
            FakeEvent(
                id="evt_1",
                task_id=task_id,
                seq=1,
                type="task_started",
                payload={"mode": "fast"},
            )
        ]

    async def list_deliverables(self, task_id: str) -> list[FakeFile]:
        if task_id != self._task.id:
            return []
        return [FakeFile(id="fil_1", task_id=task_id, path="report.md")]


@pytest.mark.asyncio
async def test_share_create_public_replay_and_revoked_returns_404(
    deterministic_env: Any,
) -> None:
    _ = deterministic_env
    task = FakeTask(id="tsk_01", user_id="usr_owner", title="Market Analysis")
    uow = StubShareUoW(task)
    owner = AuthenticatedUser(id="usr_owner", email="owner@example.com", name="Owner")
    cfg = Settings()

    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: owner
    app.dependency_overrides[get_uow] = lambda: uow
    app.dependency_overrides[get_app_settings] = lambda: cfg

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost:8000"
    ) as client:
        created = await client.post(
            "/v1/tasks/tsk_01/share", json={"expires_in_seconds": 3600}
        )
        assert created.status_code == 200
        body = created.json()
        token = body["token"]
        assert body["share_url"].endswith(f"/share/{token}")
        assert body["expires_at"] is not None

        replay = await client.get(f"/v1/share/{token}")
        assert replay.status_code == 200
        rep_data = replay.json()
        assert rep_data["task"]["id"] == "tsk_01"
        assert len(rep_data["events"]) == 1
        assert rep_data["events"][0]["type"] == "task_started"
        assert len(rep_data["deliverables"]) == 1
        assert rep_data["deliverables"][0]["path"] == "report.md"

        # Revoking the share link invalidates public replay immediately (404).
        revoked = await client.delete("/v1/tasks/tsk_01/share")
        assert revoked.status_code == 200
        assert revoked.json() == {"ok": True}

        after_revoke = await client.get(f"/v1/share/{token}")
        assert after_revoke.status_code == 404
        assert after_revoke.json()["code"] == "NOT_FOUND_TASK"

        # Cross-tenant share attempt returns 404.
        other = AuthenticatedUser(
            id="usr_intruder", email="bad@example.com", name="Intruder"
        )
        app.dependency_overrides[get_current_user] = lambda: other
        idor = await client.post("/v1/tasks/tsk_01/share")
        assert idor.status_code == 404
