"""Unit tests for the shell_write_stdin tool implementation.

Callers: pytest test runner (B10 tool test suite).
Constraints: Tests press_enter newline handling and missing/closed session errors.
"""

from __future__ import annotations

from pathlib import Path

import httpx

from packages.contracts.common import new_step_id, new_task_id
from packages.contracts.errors import ErrorCode
from packages.sandbox.client import ToolServerClient
from packages.sandbox.toolserver.app import create_toolserver_app
from packages.sandbox.toolserver.config import ToolServerConfig
from packages.tools.base import ToolContext
from packages.tools.errors import ToolExecutionError
from packages.tools.sandbox_binding import SandboxBinding
from packages.tools.shell_write_stdin import TOOL, ShellWriteStdinArgs


class _RecordingStdinSandbox:
    def __init__(self, *, fail_status: int | None = None) -> None:
        self.fail_status = fail_status
        self.writes: list[tuple[str, str]] = []

    async def write_stdin(self, session_id: str, data: str) -> dict[str, object]:
        if self.fail_status == 409:
            raise ToolExecutionError(
                ErrorCode.INVALID_TRANSITION,
                "PTY session exited",
                details={"status_code": 409},
            )
        self.writes.append((session_id, data))
        return {
            "session_id": session_id,
            "alive": True,
            "output": f"echo:{data}",
            "cursor": len(data),
            "exit_code": None,
        }


async def test_shell_write_stdin_press_enter_true_and_false(tmp_path: Path) -> None:
    sb = _RecordingStdinSandbox()
    ctx = ToolContext(
        task_id=new_task_id(),
        step_id=new_step_id(),
        sandbox=sb,  # type: ignore[arg-type]
        workspace_dir=tmp_path,
    )
    res_enter = await TOOL.run(
        ShellWriteStdinArgs(session_id="pty-1", text="yes", press_enter=True), ctx
    )
    assert res_enter.ok is True
    assert isinstance(res_enter.output, dict)
    assert sb.writes[0] == ("pty-1", "yes\n")
    assert res_enter.output["output"] == "echo:yes\n"

    res_raw = await TOOL.run(
        ShellWriteStdinArgs(session_id="pty-1", text="raw", press_enter=False), ctx
    )
    assert res_raw.ok is True
    assert sb.writes[1] == ("pty-1", "raw")


async def test_shell_write_stdin_closed_or_missing_session_returns_error(
    tmp_path: Path,
) -> None:
    sb_closed = _RecordingStdinSandbox(fail_status=409)
    ctx_closed = ToolContext(
        task_id=new_task_id(),
        step_id=new_step_id(),
        sandbox=sb_closed,  # type: ignore[arg-type]
        workspace_dir=tmp_path,
    )
    res_closed = await TOOL.run(
        ShellWriteStdinArgs(session_id="pty-dead", text="hi"), ctx_closed
    )
    assert res_closed.ok is False
    assert res_closed.error is not None
    assert res_closed.error.code == ErrorCode.INVALID_TRANSITION

    app = create_toolserver_app(ToolServerConfig(workspace_root=tmp_path))
    client = ToolServerClient(
        "http://toolserver",
        transport=httpx.ASGITransport(app=app),
        max_retries=0,
    )
    task_id = new_task_id()
    binding = SandboxBinding.from_client(client, task_id, workspace_dir=tmp_path)
    ctx_missing = ToolContext(
        task_id=task_id,
        step_id=new_step_id(),
        sandbox=binding,
        workspace_dir=tmp_path,
    )
    try:
        res_missing = await TOOL.run(
            ShellWriteStdinArgs(session_id="unknown-pty", text="ls"),
            ctx_missing,
        )
    finally:
        await client.aclose()

    assert res_missing.ok is False
    assert res_missing.error is not None
    assert res_missing.error.code == ErrorCode.NOT_FOUND_FILE
