"""Integration roundtrip tests for shell_* and file_* tools against Sandbox/ToolServer.

Callers: pytest integration suite (B10).
Constraints: Runs FakeProvider + ASGI ToolServer always; skips live Docker if no socket.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import httpx
import pytest

from packages.contracts.common import new_step_id, new_task_id
from packages.sandbox.client import ToolServerClient
from packages.sandbox.manager import SandboxManager
from packages.sandbox.providers.docker import DockerProvider
from packages.sandbox.providers.fake import FakeProvider
from packages.sandbox.toolserver.app import create_toolserver_app
from packages.sandbox.toolserver.config import ToolServerConfig
from packages.tools.base import ToolContext
from packages.tools.executor import ToolExecutor
from packages.tools.file_edit import FileEditTool
from packages.tools.file_list import FileListTool
from packages.tools.file_read import FileReadTool
from packages.tools.file_search import FileSearchTool
from packages.tools.file_write import FileWriteTool
from packages.tools.registry import ToolRegistry
from packages.tools.sandbox_binding import SandboxBinding
from packages.tools.shell_exec import ShellExecTool
from packages.tools.shell_kill import ShellKillTool
from packages.tools.shell_view import ShellViewTool
from packages.tools.shell_write_stdin import ShellWriteStdinTool

_DOCKER_SOCK = Path("/var/run/docker.sock")


def _build_registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register_many(
        [
            ShellExecTool(),
            ShellViewTool(),
            ShellKillTool(),
            ShellWriteStdinTool(),
            FileReadTool(),
            FileWriteTool(),
            FileEditTool(),
            FileSearchTool(),
            FileListTool(),
        ]
    )
    return registry


@pytest.mark.integration
async def test_fake_provider_and_asgi_toolserver_full_roundtrip(
    test_settings: Any,
) -> None:
    provider = FakeProvider(settings=test_settings)
    manager = SandboxManager(
        provider=provider, settings=test_settings, wait_ready=False
    )
    task_id = new_task_id()
    info = await manager.get_or_create(task_id)
    ws_dir = provider.get_workdir(str(info.id))

    app = create_toolserver_app(ToolServerConfig(workspace_root=ws_dir))
    client = ToolServerClient(
        "http://toolserver",
        transport=httpx.ASGITransport(app=app),
        max_retries=0,
    )
    binding = SandboxBinding.from_client(
        client, task_id, sandbox_id=str(info.id), workspace_dir=ws_dir
    )
    ctx = ToolContext(
        task_id=task_id,
        step_id=new_step_id(),
        sandbox=binding,
        sandbox_id=info.id,
        workspace_dir=ws_dir,
    )
    executor = ToolExecutor(_build_registry())

    try:
        w_res = await executor.execute(
            "file_write",
            {"path": "pkg/hello.py", "content": "MSG = 'draft'\nprint(MSG)\n"},
            ctx,
        )
        assert w_res.ok is True

        e_res = await executor.execute(
            "file_edit",
            {
                "path": "pkg/hello.py",
                "old": "MSG = 'draft'",
                "new": "MSG = 'shipped'",
            },
            ctx,
        )
        assert e_res.ok is True

        r_res = await executor.execute("file_read", {"path": "pkg/hello.py"}, ctx)
        assert r_res.ok is True
        assert isinstance(r_res.output, dict)
        assert "shipped" in str(r_res.output["content"])

        s_res = await executor.execute(
            "file_search",
            {"pattern": "shipped", "mode": "grep", "path": "pkg"},
            ctx,
        )
        assert s_res.ok is True
        assert isinstance(s_res.output, dict)
        assert s_res.output["count"] == 1

        l_res = await executor.execute("file_list", {"path": ".", "depth": 2}, ctx)
        assert l_res.ok is True
        assert isinstance(l_res.output, dict)
        assert any(e["path"] == "pkg/hello.py" for e in l_res.output["entries"])

        sh_res = await executor.execute(
            "shell_exec", {"command": "python3 pkg/hello.py"}, ctx
        )
        assert sh_res.ok is True
        assert isinstance(sh_res.output, dict)
        assert sh_res.output["exit_code"] == 0
        assert "shipped" in str(sh_res.output["stdout"])

        bg_cmd = (
            "python3 -c 'import time; print(\"ready\", flush=True); time.sleep(10)'"
        )
        bg_res = await executor.execute(
            "shell_exec",
            {"command": bg_cmd, "background": True},
            ctx,
        )
        assert bg_res.ok is True
        assert isinstance(bg_res.output, dict)
        sid = str(bg_res.output["session_id"])

        kill_res = await executor.execute("shell_kill", {"session_id": sid}, ctx)
        assert kill_res.ok is True
    finally:
        await client.aclose()
        await provider.delete(str(info.id))


@pytest.mark.integration
@pytest.mark.skipif(
    not _DOCKER_SOCK.exists() or os.environ.get("RUN_LIVE_DOCKER_TESTS") != "1",
    reason="Set RUN_LIVE_DOCKER_TESTS=1 with Docker, a sandbox image and app env",
)
async def test_live_docker_provider_roundtrip(tmp_path: Path) -> None:
    provider = DockerProvider()
    manager = SandboxManager(provider=provider)
    task_id = new_task_id()
    info = await manager.get_or_create(task_id)
    binding = SandboxBinding.from_manager(manager, task_id, workspace_dir=tmp_path)
    ctx = ToolContext(
        task_id=task_id,
        step_id=new_step_id(),
        sandbox=binding,
        workspace_dir=tmp_path,
    )
    executor = ToolExecutor(_build_registry())
    try:
        res = await executor.execute("shell_exec", {"command": "echo docker-ok"}, ctx)
        assert res.ok is True
    finally:
        await provider.delete(str(info.id))
