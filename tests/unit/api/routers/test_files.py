"""Unit tests for files router: IDOR prevention and expired signed URL rejection."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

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
from apps.api.routers.files import router
from apps.api.services.file_service import FileService
from packages.config.settings import Settings


@dataclass
class FakeTask:
    id: str
    user_id: str


@dataclass
class FakeFile:
    id: str
    task_id: str
    path: str
    mime: str = "text/plain"
    size: int = 12
    storage_key: str = "tasks/tsk_01/notes.txt"
    is_deliverable: bool = True


class StubFilesUoW:
    def __init__(self, task: FakeTask, file_row: FakeFile) -> None:
        self._task = task
        self._file = file_row
        self.tasks = self
        self.files = self

    async def get_for_user(self, task_id: str, user_id: str) -> FakeTask | None:
        if self._task.id == task_id and self._task.user_id == user_id:
            return self._task
        return None

    async def get(self, file_id: str) -> FakeFile | None:
        return self._file if file_id == self._file.id else None

    async def list_by_task(
        self, task_id: str, *, latest_only: bool = True
    ) -> list[FakeFile]:
        _ = latest_only
        return [self._file] if task_id == self._task.id else []

    async def list_deliverables(self, task_id: str) -> list[FakeFile]:
        return [self._file] if task_id == self._task.id else []


@pytest.mark.asyncio
async def test_files_router_blocks_idor_and_expired_signed_links(
    deterministic_env: Any,
) -> None:
    _ = deterministic_env
    cfg = Settings()
    f1 = FakeFile(id="fil_01", task_id="tsk_01", path="notes.txt")
    uow = StubFilesUoW(FakeTask(id="tsk_01", user_id="usr_alice"), f1)
    alice = AuthenticatedUser(id="usr_alice", email="alice@example.com", name="Alice")
    bob = AuthenticatedUser(id="usr_bob", email="bob@example.com", name="Bob")
    actor = [alice]

    app = FastAPI()
    register_exception_handlers(app)
    app.state.file_service = FileService(
        cfg, object_store={"tasks/tsk_01/notes.txt": b"hello world\n"}
    )
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: actor[0]
    app.dependency_overrides[get_uow] = lambda: uow
    app.dependency_overrides[get_app_settings] = lambda: cfg

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost:8000"
    ) as client:
        list_ok = await client.get("/v1/tasks/tsk_01/files")
        assert list_ok.status_code == 200
        assert len(list_ok.json()["items"]) == 1

        signed_resp = await client.get("/v1/files/fil_01")
        assert signed_resp.status_code == 200
        signed_url = signed_resp.json()["url"]

        # Valid signed URL streams file with nosniff and attachment headers.
        dl_ok = await client.get(signed_url)
        assert dl_ok.status_code == 200
        assert dl_ok.content == b"hello world\n"
        assert dl_ok.headers["x-content-type-options"] == "nosniff"
        assert 'filename="notes.txt"' in dl_ok.headers["content-disposition"]

        # Expired signed URL (exp=1000 in the past, re-signed by FileService) -> 401.
        expired = await app.state.file_service.create_signed_download_url(
            uow, file_id="fil_01", user_id="usr_alice", ttl_seconds=10, now=1_000_000
        )
        dl_exp = await client.get(expired.url)
        assert dl_exp.status_code == 401
        assert dl_exp.json()["code"] == "AUTH_TOKEN_EXPIRED"

        # Tampered query param invalidates HMAC signature -> 401.
        parsed = urlsplit(signed_url)
        q = dict(parse_qsl(parsed.query))
        q["sig"] = "0" * 64
        tampered_url = urlunsplit(
            (parsed.scheme, parsed.netloc, parsed.path, urlencode(q), "")
        )
        assert (await client.get(tampered_url)).status_code == 401

        # Cross-tenant User B cannot list, sign, or ZIP User A's files (404).
        actor[0] = bob
        assert (await client.get("/v1/tasks/tsk_01/files")).status_code == 404
        assert (await client.get("/v1/files/fil_01")).status_code == 404
        assert (await client.post("/v1/tasks/tsk_01/files/zip")).status_code == 404
