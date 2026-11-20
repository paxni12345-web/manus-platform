"""Unit tests for `packages.tools.result_store`.

Callers: Pytest B09 unit test suite.
Constraints: Tests save/load roundtrips on InMemory and WorkspaceArtifactStore.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import pytest

from packages.contracts.tool import ToolResult
from packages.tools.base import SandboxPort
from packages.tools.errors import ToolExecutionError
from packages.tools.result_store import (
    InMemoryArtifactStore,
    ToolResultStore,
    WorkspaceArtifactStore,
)


class _SpySandbox:
    task_id = "task-store-1"

    def __init__(self) -> None:
        self.written: list[tuple[str, str]] = []

    async def write_file(
        self, path: str, content: str, *, create_dirs: bool = True
    ) -> dict[str, Any]:
        self.written.append((path, content))
        return {"ok": True}


@pytest.mark.asyncio
async def test_result_store_memory_save_and_load_roundtrip() -> None:
    sandbox = _SpySandbox()
    store = ToolResultStore(
        object_store=InMemoryArtifactStore(),
        sandbox=cast(SandboxPort, sandbox),
    )

    record = await store.save(
        task_id="task-1",
        step_id="step-2",
        tool_name="file_read",
        result=ToolResult(ok=True, output="truncated"),
        full_output={"text": "complete full output"},
        truncated=True,
        offload_path=".agent/tool_outputs/step-2-file_read.txt",
    )

    loaded = await store.load(record.result_ref)
    assert loaded.task_id == "task-1"
    assert loaded.step_id == "step-2"
    assert loaded.output == {"text": "complete full output"}
    assert loaded.truncated is True
    assert loaded.offload_path == ".agent/tool_outputs/step-2-file_read.txt"

    by_step = await store.load_for_step("task-1", "step-2", "file_read")
    assert by_step.result_ref == record.result_ref
    assert len(sandbox.written) == 1
    assert sandbox.written[0][0] == ".agent/results/step-2-file_read.json"


@pytest.mark.asyncio
async def test_workspace_artifact_store_persists_and_guards_missing(
    tmp_path: Path,
) -> None:
    ws_store = WorkspaceArtifactStore(tmp_path)
    store = ToolResultStore(object_store=ws_store)

    saved = await store.save(
        task_id="task-ws",
        step_id="step-1",
        tool_name="shell_exec",
        result=ToolResult(ok=True, output="ok-output"),
    )
    loaded = await store.load(saved.result_ref)
    assert loaded.output == "ok-output"
    assert (tmp_path / saved.result_ref).is_file()

    with pytest.raises(ToolExecutionError, match="not found"):
        await ws_store.get_bytes("tool-results/missing.json")
