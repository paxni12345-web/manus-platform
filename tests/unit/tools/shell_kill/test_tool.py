"""Unit tests for the shell_kill tool implementation.

Callers: pytest test runner (B10 tool test suite).
Constraints: Tests killing an active background session and idempotent second kill.
"""

from __future__ import annotations

from pathlib import Path

import httpx

from packages.contracts.common import new_step_id, new_task_id
from packages.sandbox.client import ToolServerClient
from packages.sandbox.toolserver.app import create_toolserver_app
from packages.sandbox.toolserver.config import ToolServerConfig
from packages.tools.base import ToolContext
from packages.tools.sandbox_binding import SandboxBinding
from packages.tools.shell_exec import TOOL as SHELL_EXEC_TOOL
from packages.tools.shell_exec import ShellExecArgs
from packages.tools.shell_kill import TOOL, ShellKillArgs


async def test_shell_kill_terminates_session_and_is_idempotent(tmp_path: Path) -> None:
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
        started = await SHELL_EXEC_TOOL.run(
            ShellExecArgs(
                command="python3 -c 'import time; time.sleep(30)'",
                background=True,
            ),
            ctx,
        )
        assert started.ok is True
        assert isinstance(started.output, dict)
        session_id = str(started.output["session_id"])

        first_kill = await TOOL.run(
            ShellKillArgs(session_id=session_id, signal="SIGTERM"), ctx
        )
        assert first_kill.ok is True
        assert isinstance(first_kill.output, dict)
        assert first_kill.output["killed"] is True
        assert first_kill.output["already_exited"] is False
        assert first_kill.output["status"] == "exited"

        second_kill = await TOOL.run(
            ShellKillArgs(session_id="non-existent-session", signal="SIGKILL"),
            ctx,
        )
        assert second_kill.ok is True
        assert isinstance(second_kill.output, dict)
        assert second_kill.output["killed"] is True
        assert second_kill.output["already_exited"] is True
        assert second_kill.output["status"] == "exited"
    finally:
        await client.aclose()
