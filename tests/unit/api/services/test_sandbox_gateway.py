"""Unit tests for SandboxGateway: tenant isolation, file read, and port preview."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from apps.api.services.sandbox_gateway import SandboxGateway
from packages.config.settings import Settings
from packages.contracts.errors import AppError, ErrorCode


@dataclass
class FakeTask:
    id: str
    user_id: str
    sandbox_id: str | None = "sbx_01"


@dataclass
class FakeSandbox:
    id: str
    task_id: str = "tsk_01"
    status: str = "busy"
    endpoint: str = "http://127.0.0.1:9100"


@dataclass
class FakeEvent:
    id: str
    task_id: str
    seq: int
    type: str
    payload: dict[str, Any]
    created_at: datetime = datetime(2026, 11, 15, 10, 0, tzinfo=UTC)


class StubGatewayUoW:
    def __init__(self, task: FakeTask, sandbox: FakeSandbox) -> None:
        self._task = task
        self._sandbox = sandbox
        self.tasks = self
        self.sandboxes = self
        self.events = self

    async def get_for_user(self, task_id: str, user_id: str) -> FakeTask | None:
        if self._task.id == task_id and self._task.user_id == user_id:
            return self._task
        return None

    async def get(self, sandbox_id: str) -> FakeSandbox | None:
        return self._sandbox if sandbox_id == self._sandbox.id else None

    async def list_since(
        self, task_id: str, since_seq: int = 0, limit: int = 500
    ) -> list[FakeEvent]:
        _ = (since_seq, limit)
        if task_id != self._task.id:
            return []
        return [
            FakeEvent(
                id="evt_bf_1",
                task_id=task_id,
                seq=1,
                type="browser_frame",
                payload={
                    "image_ref": "tasks/tsk_01/frames/001.png",
                    "url": "https://example.com",
                    "title": "Example",
                },
            )
        ]


@pytest.mark.asyncio
async def test_sandbox_gateway_blocks_other_users_and_serves_owner(
    deterministic_env: Any, tmp_workspace: Path
) -> None:
    _ = deterministic_env
    cfg = Settings()
    task = FakeTask(id="tsk_01", user_id="usr_alice", sandbox_id="sbx_01")
    sbx = FakeSandbox(id="sbx_01")
    uow = StubGatewayUoW(task, sbx)
    gw = SandboxGateway(cfg)

    (tmp_workspace / "output.txt").write_text("sandbox result", encoding="utf-8")

    # User B cannot read User A's sandbox file, port preview, or browser frame.
    with pytest.raises(AppError) as err_file:
        await gw.read_sandbox_file(
            uow,
            task_id="tsk_01",
            user_id="usr_bob",
            path="output.txt",
            workspace_root=tmp_workspace,
        )
    assert err_file.value.code == ErrorCode.NOT_FOUND_TASK

    with pytest.raises(AppError) as err_port:
        await gw.create_port_preview_url(
            uow, task_id="tsk_01", user_id="usr_bob", port=3000
        )
    assert err_port.value.code == ErrorCode.NOT_FOUND_TASK

    # Owner User A succeeds and path traversal is blocked.
    data = await gw.read_sandbox_file(
        uow,
        task_id="tsk_01",
        user_id="usr_alice",
        path="output.txt",
        workspace_root=tmp_workspace,
    )
    assert data == b"sandbox result"

    with pytest.raises(AppError) as trav_err:
        await gw.read_sandbox_file(
            uow,
            task_id="tsk_01",
            user_id="usr_alice",
            path="../etc/passwd",
            workspace_root=tmp_workspace,
        )
    assert trav_err.value.code == ErrorCode.PATH_TRAVERSAL

    grant = await gw.create_port_preview_url(
        uow, task_id="tsk_01", user_id="usr_alice", port=8080, now=1_700_000_000
    )
    verified = gw.verify_port_preview_url(grant.preview_url, now=1_700_000_100)
    assert verified.query_params["uid"] == ["usr_alice"]

    frame = await gw.get_latest_browser_frame(
        uow, task_id="tsk_01", user_id="usr_alice"
    )
    assert frame is not None
    assert frame["url"] == "https://example.com"
