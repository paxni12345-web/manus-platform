"""Unit tests for the file_write tool implementation.

Callers: pytest test runner (B10 tool test suite).
Constraints: Tests create/overwrite, append, traversal, 5 MiB cap, FileRef + event.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import httpx
import pytest
from pydantic import ValidationError

from packages.contracts.common import new_step_id, new_task_id
from packages.contracts.errors import ErrorCode
from packages.contracts.events.base import EventType
from packages.sandbox.client import ToolServerClient
from packages.sandbox.toolserver.app import create_toolserver_app
from packages.sandbox.toolserver.config import ToolServerConfig
from packages.tools.base import ToolContext
from packages.tools.file_write import MAX_WRITE_BYTES, TOOL, FileWriteArgs
from packages.tools.sandbox_binding import SandboxBinding


class _RecordingEmitter:
    def __init__(self) -> None:
        self.events: list[tuple[str, EventType, dict[str, Any]]] = []

    async def emit(
        self, task_id: Any, event_type: EventType, payload: dict[str, Any]
    ) -> None:
        self.events.append((str(task_id), event_type, payload))


async def test_file_write_creates_dirs_appends_and_emits_event(
    tmp_path: Path,
) -> None:
    app = create_toolserver_app(ToolServerConfig(workspace_root=tmp_path))
    client = ToolServerClient(
        "http://toolserver",
        transport=httpx.ASGITransport(app=app),
        max_retries=0,
    )
    task_id = new_task_id()
    emitter = _RecordingEmitter()
    binding = SandboxBinding.from_client(client, task_id, workspace_dir=tmp_path)
    ctx = ToolContext(
        task_id=task_id,
        step_id=new_step_id(),
        sandbox=binding,
        workspace_dir=tmp_path,
        event_emitter=emitter,
    )
    try:
        res1 = await TOOL.run(
            FileWriteArgs(path="nested/dir/notes.txt", content="alpha\n"), ctx
        )
        assert res1.ok is True
        assert (tmp_path / "nested" / "dir" / "notes.txt").read_text(
            encoding="utf-8"
        ) == "alpha\n"
        assert len(res1.artifacts) == 1
        ref = res1.artifacts[0]
        assert ref.path == "nested/dir/notes.txt"
        assert ref.size == 6
        assert ref.sha256 == hashlib.sha256(b"alpha\n").hexdigest()
        assert len(emitter.events) == 1
        assert emitter.events[0][1] == EventType.file_created

        res2 = await TOOL.run(
            FileWriteArgs(path="nested/dir/notes.txt", content="beta\n", append=True),
            ctx,
        )
        assert res2.ok is True
        assert (tmp_path / "nested" / "dir" / "notes.txt").read_text(
            encoding="utf-8"
        ) == "alpha\nbeta\n"

        res3 = await TOOL.run(
            FileWriteArgs(path="fresh_append.txt", content="first", append=True),
            ctx,
        )
        assert res3.ok is True
        assert (tmp_path / "fresh_append.txt").read_text(encoding="utf-8") == "first"
    finally:
        await client.aclose()


def test_file_write_rejects_traversal_and_oversized_payload() -> None:
    with pytest.raises(ValidationError):
        FileWriteArgs(path="../outside.txt", content="bad")
    with pytest.raises(ValidationError):
        FileWriteArgs(path="huge.txt", content="a" * (MAX_WRITE_BYTES + 1))


async def test_file_write_append_exceeding_max_bytes_returns_error(
    tmp_path: Path,
) -> None:
    target = tmp_path / "chunk.txt"
    target.write_text("A" * (MAX_WRITE_BYTES - 10), encoding="utf-8")

    app = create_toolserver_app(ToolServerConfig(workspace_root=tmp_path))
    client = ToolServerClient(
        "http://toolserver",
        transport=httpx.ASGITransport(app=app),
        max_retries=0,
    )
    task_id = new_task_id()
    binding = SandboxBinding.from_client(client, task_id, workspace_dir=tmp_path)
    ctx = ToolContext(
        task_id=task_id,
        step_id=new_step_id(),
        sandbox=binding,
        workspace_dir=tmp_path,
    )
    try:
        res = await TOOL.run(
            FileWriteArgs(path="chunk.txt", content="B" * 50, append=True), ctx
        )
    finally:
        await client.aclose()

    assert res.ok is False
    assert res.error is not None
    assert res.error.code == ErrorCode.VALIDATION_ERROR
