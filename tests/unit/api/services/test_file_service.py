"""Unit tests for FileService: owner-only access, signed URLs, and ZIP deliverables."""

from __future__ import annotations

import io
import zipfile
from dataclasses import dataclass
from typing import Any

import pytest

from apps.api.services.file_service import FileService
from packages.config.settings import Settings
from packages.contracts.errors import AppError, ErrorCode


@dataclass
class FakeTask:
    id: str
    user_id: str


@dataclass
class FakeFile:
    id: str
    task_id: str
    path: str
    mime: str = "text/markdown"
    size: int = 18
    storage_key: str = "tasks/tsk_1/summary.md"
    is_deliverable: bool = True


class StubFileUoW:
    def __init__(self, task: FakeTask, files: list[FakeFile]) -> None:
        self._task = task
        self._files = {f.id: f for f in files}
        self.tasks = self
        self.files = self

    async def get_for_user(self, task_id: str, user_id: str) -> FakeTask | None:
        if self._task.id == task_id and self._task.user_id == user_id:
            return self._task
        return None

    async def get(self, file_id: str) -> FakeFile | None:
        return self._files.get(file_id)

    async def list_by_task(
        self, task_id: str, *, latest_only: bool = True
    ) -> list[FakeFile]:
        _ = latest_only
        return [f for f in self._files.values() if f.task_id == task_id]

    async def list_deliverables(self, task_id: str) -> list[FakeFile]:
        return [
            f for f in self._files.values() if f.task_id == task_id and f.is_deliverable
        ]


@pytest.mark.asyncio
async def test_file_service_enforces_ownership_and_signs_downloads(
    deterministic_env: Any,
) -> None:
    _ = deterministic_env
    cfg = Settings()
    f1 = FakeFile(
        id="fil_01",
        task_id="tsk_01",
        path="reports/summary.md",
        storage_key="tasks/tsk_01/summary.md",
    )
    uow = StubFileUoW(FakeTask(id="tsk_01", user_id="usr_alice"), [f1])
    store = {"tasks/tsk_01/summary.md": b"# Summary Report\n"}
    svc = FileService(cfg, object_store=store)

    listing = await svc.list_task_files(uow, task_id="tsk_01", user_id="usr_alice")
    assert len(listing.items) == 1
    assert listing.items[0].path == "reports/summary.md"

    # Non-owner access raises 404 NOT_FOUND_TASK / NOT_FOUND_FILE.
    with pytest.raises(AppError) as task_err:
        await svc.list_task_files(uow, task_id="tsk_01", user_id="usr_bob")
    assert task_err.value.code == ErrorCode.NOT_FOUND_TASK

    with pytest.raises(AppError) as file_err:
        await svc.create_signed_download_url(uow, file_id="fil_01", user_id="usr_bob")
    assert file_err.value.code == ErrorCode.NOT_FOUND_FILE

    # Owner receives valid signed URL that expires after TTL.
    signed = await svc.create_signed_download_url(
        uow, file_id="fil_01", user_id="usr_alice", ttl_seconds=60, now=1_700_000_000
    )
    dl = await svc.download_by_signed_url(
        uow, file_id="fil_01", full_url=signed.url, now=1_700_000_030
    )
    assert dl.content == b"# Summary Report\n"
    assert dl.headers["X-Content-Type-Options"] == "nosniff"
    assert 'filename="summary.md"' in dl.headers["Content-Disposition"]

    with pytest.raises(AppError) as exp_err:
        await svc.download_by_signed_url(
            uow, file_id="fil_01", full_url=signed.url, now=1_700_000_120
        )
    assert exp_err.value.code == ErrorCode.AUTH_TOKEN_EXPIRED

    # ZIP bundle contains the deliverable file.
    zip_signed = await svc.create_deliverables_zip(
        uow, task_id="tsk_01", user_id="usr_alice", now=1_700_000_000
    )
    assert "deliverables.zip" in zip_signed.url
    zip_keys = [k for k in store if k.endswith("deliverables.zip")]
    assert len(zip_keys) == 1
    with zipfile.ZipFile(io.BytesIO(store[zip_keys[0]])) as zf:
        assert zf.read("reports/summary.md") == b"# Summary Report\n"
