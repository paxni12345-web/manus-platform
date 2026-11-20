"""Unit tests for the file_list tool implementation.

Callers: pytest test runner (B10 tool test suite).
Constraints: Tests depth limit, hidden dotfile filtering, and 500-entry cap.
"""

from __future__ import annotations

from pathlib import Path

import httpx

from packages.contracts.common import new_step_id, new_task_id
from packages.sandbox.client import ToolServerClient
from packages.sandbox.toolserver.app import create_toolserver_app
from packages.sandbox.toolserver.config import ToolServerConfig
from packages.tools.base import ToolContext
from packages.tools.file_list import TOOL, FileListArgs
from packages.tools.sandbox_binding import SandboxBinding


async def test_file_list_depth_and_hidden_controls(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text("SECRET=1\n", encoding="utf-8")
    (tmp_path / ".hidden").mkdir()
    (tmp_path / ".hidden" / "inside.txt").write_text("h", encoding="utf-8")
    (tmp_path / "a" / "b" / "c").mkdir(parents=True)
    (tmp_path / "a" / "top.txt").write_text("top", encoding="utf-8")
    (tmp_path / "a" / "b" / "mid.txt").write_text("mid", encoding="utf-8")
    (tmp_path / "a" / "b" / "c" / "deep.txt").write_text("deep", encoding="utf-8")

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
        depth1 = await TOOL.run(
            FileListArgs(path=".", depth=1, include_hidden=False), ctx
        )
        assert depth1.ok is True
        assert isinstance(depth1.output, dict)
        paths_d1 = [e["path"] for e in depth1.output["entries"]]
        assert paths_d1 == ["a"]

        depth2 = await TOOL.run(
            FileListArgs(path=".", depth=2, include_hidden=False), ctx
        )
        assert depth2.ok is True
        assert isinstance(depth2.output, dict)
        paths_d2 = [e["path"] for e in depth2.output["entries"]]
        assert "a/top.txt" in paths_d2
        assert "a/b" in paths_d2
        assert "a/b/mid.txt" not in paths_d2
        assert ".env" not in paths_d2

        with_hidden = await TOOL.run(
            FileListArgs(path=".", depth=2, include_hidden=True), ctx
        )
        assert with_hidden.ok is True
        assert isinstance(with_hidden.output, dict)
        hidden_paths = [e["path"] for e in with_hidden.output["entries"]]
        assert ".env" in hidden_paths
        assert ".hidden/inside.txt" in hidden_paths
    finally:
        await client.aclose()


async def test_file_list_caps_at_500_entries(tmp_path: Path) -> None:
    bulk = tmp_path / "bulk"
    bulk.mkdir()
    for i in range(525):
        (bulk / f"f_{i:04d}.txt").write_text("x", encoding="utf-8")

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
        res = await TOOL.run(FileListArgs(path="bulk", depth=1), ctx)
    finally:
        await client.aclose()

    assert res.ok is True
    assert isinstance(res.output, dict)
    assert res.output["total_returned"] == 500
    assert res.output["truncated"] is True
