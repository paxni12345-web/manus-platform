"""Unit tests for the shell_view tool implementation.

Callers: pytest test runner (B10 tool test suite).
Constraints: Verifies running/exited status, exact tail_lines slicing, and 404 error.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import httpx

from packages.contracts.common import new_step_id, new_task_id
from packages.contracts.errors import ErrorCode
from packages.sandbox.client import ToolServerClient
from packages.sandbox.toolserver.app import create_toolserver_app
from packages.sandbox.toolserver.config import ToolServerConfig
from packages.tools.base import SandboxPort, ToolContext
from packages.tools.sandbox_binding import SandboxBinding
from packages.tools.shell_view import TOOL, ShellViewArgs


class _FakeViewSandbox:
    def __init__(self, payload: dict[str, Any]) -> None:
        self.payload = payload

    async def exec_shell(self, command: str, **kwargs: Any) -> dict[str, Any]:
        return {}

    async def read_file(self, path: str, **kwargs: Any) -> dict[str, Any]:
        return {}

    async def write_file(
        self, path: str, content: str, **kwargs: Any
    ) -> dict[str, Any]:
        return {}

    async def request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        return dict(self.payload)


async def test_shell_view_tail_lines_and_statuses(tmp_path: Path) -> None:
    lines = [f"line-{i}" for i in range(1, 21)]
    sb_running = _FakeViewSandbox(
        {
            "session_id": "s-1",
            "output": "\n".join(lines),
            "cursor": 120,
            "alive": True,
            "exit_code": None,
        }
    )
    ctx_run = ToolContext(
        task_id=new_task_id(),
        step_id=new_step_id(),
        sandbox=cast(SandboxPort, sb_running),
        workspace_dir=tmp_path,
    )
    res_run = await TOOL.run(ShellViewArgs(session_id="s-1", tail_lines=5), ctx_run)
    assert res_run.ok is True
    assert isinstance(res_run.output, dict)
    assert res_run.output["status"] == "running"
    assert res_run.output["alive"] is True
    assert res_run.output["total_lines"] == 20
    assert res_run.output["returned_lines"] == 5
    assert res_run.output["truncated"] is True
    assert res_run.output["output"] == "\n".join(lines[-5:])

    sb_exited = _FakeViewSandbox(
        {
            "session_id": "s-2",
            "output": "done-1\ndone-2\n",
            "cursor": 14,
            "alive": False,
            "exit_code": 0,
        }
    )
    ctx_exit = ToolContext(
        task_id=new_task_id(),
        step_id=new_step_id(),
        sandbox=cast(SandboxPort, sb_exited),
        workspace_dir=tmp_path,
    )
    res_exit = await TOOL.run(ShellViewArgs(session_id="s-2", tail_lines=10), ctx_exit)
    assert res_exit.ok is True
    assert isinstance(res_exit.output, dict)
    assert res_exit.output["status"] == "exited"
    assert res_exit.output["alive"] is False
    assert res_exit.output["exit_code"] == 0
    assert res_exit.output["truncated"] is False


async def test_shell_view_missing_session_returns_structured_error(
    tmp_path: Path,
) -> None:
    app = create_toolserver_app(ToolServerConfig(workspace_root=tmp_path))
    transport = httpx.ASGITransport(app=app)
    client = ToolServerClient("http://toolserver", transport=transport, max_retries=0)
    task_id = new_task_id()
    binding = SandboxBinding.from_client(client, task_id, workspace_dir=tmp_path)
    ctx = ToolContext(
        task_id=task_id,
        step_id=new_step_id(),
        sandbox=binding,
        workspace_dir=tmp_path,
    )
    try:
        res = await TOOL.run(ShellViewArgs(session_id="missing-999"), ctx)
    finally:
        await client.aclose()

    assert res.ok is False
    assert res.error is not None
    assert res.error.code == ErrorCode.NOT_FOUND_FILE
    assert "missing-999" in res.error.message
