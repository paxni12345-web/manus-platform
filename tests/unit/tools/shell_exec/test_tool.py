"""Unit tests for the shell_exec tool implementation.

Callers: pytest test runner (B10 tool test suite).
Constraints: Tests policy gates, exit codes, timeout, background, truncation, events.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import pytest

from packages.config.limits import MAX_TOOL_OUTPUT_BYTES
from packages.contracts.common import new_step_id, new_task_id
from packages.contracts.errors import ErrorCode
from packages.contracts.events.base import EventType
from packages.tools.base import SandboxPort, ToolContext
from packages.tools.errors import NeedsApproval, PolicyDenied, ToolTimeout
from packages.tools.executor import ToolExecutor
from packages.tools.registry import ToolRegistry
from packages.tools.shell_exec import TOOL, ShellExecArgs, ShellExecTool


class _RecordingEmitter:
    def __init__(self) -> None:
        self.events: list[tuple[str, EventType, dict[str, Any]]] = []

    async def emit(
        self, task_id: Any, event_type: EventType, payload: dict[str, Any]
    ) -> None:
        self.events.append((str(task_id), event_type, payload))


class _StubSandbox:
    def __init__(self, response: dict[str, Any]) -> None:
        self.response = response
        self.calls: list[dict[str, Any]] = []

    async def exec_shell(
        self,
        command: str,
        *,
        cwd: str = "/workspace",
        timeout_s: int = 60,
        env: dict[str, str] | None = None,
        background: bool = False,
        session_id: str | None = None,
    ) -> dict[str, Any]:
        self.calls.append(
            {
                "command": command,
                "cwd": cwd,
                "timeout_s": timeout_s,
                "background": background,
                "session_id": session_id,
            }
        )
        return dict(self.response)

    async def read_file(
        self, path: str, *, start_line: int = 1, end_line: int | None = None
    ) -> dict[str, Any]:
        return {}

    async def write_file(
        self, path: str, content: str, *, create_dirs: bool = True
    ) -> dict[str, Any]:
        return {}

    async def request(
        self,
        method: str,
        path: str,
        *,
        json_body: Any = None,
        params: dict[str, Any] | None = None,
        idempotent: bool = False,
        timeout_s: float | None = None,
    ) -> dict[str, Any]:
        return {}


def _make_ctx(
    tmp_path: Path,
    sandbox: _StubSandbox,
    emitter: _RecordingEmitter | None = None,
) -> ToolContext:
    return ToolContext(
        task_id=new_task_id(),
        step_id=new_step_id(),
        sandbox=cast(SandboxPort, sandbox),
        workspace_dir=tmp_path,
        event_emitter=emitter,
    )


async def test_shell_exec_zero_and_nonzero_exit_codes(tmp_path: Path) -> None:
    emitter = _RecordingEmitter()
    sb_ok = _StubSandbox(
        {"exit_code": 0, "stdout": "hello\n", "stderr": "", "duration_ms": 12}
    )
    res_ok = await TOOL.run(
        ShellExecArgs(command="echo hello", cwd="sub"),
        _make_ctx(tmp_path, sb_ok, emitter),
    )
    assert res_ok.ok is True
    assert isinstance(res_ok.output, dict)
    assert res_ok.output["exit_code"] == 0
    assert res_ok.output["stdout"] == "hello\n"
    assert sb_ok.calls[0]["cwd"] == "/workspace/sub"
    assert len(emitter.events) == 1
    assert emitter.events[0][1] == EventType.terminal_output
    assert emitter.events[0][2]["chunk"] == "hello\n"

    sb_fail = _StubSandbox(
        {"exit_code": 7, "stdout": "", "stderr": "boom\n", "duration_ms": 5}
    )
    res_fail = await TOOL.run(
        ShellExecArgs(command="exit 7"), _make_ctx(tmp_path, sb_fail, emitter)
    )
    assert res_fail.ok is True
    assert isinstance(res_fail.output, dict)
    assert res_fail.output["exit_code"] == 7
    assert res_fail.output["stderr"] == "boom\n"


async def test_shell_exec_background_returns_session_id(tmp_path: Path) -> None:
    sb = _StubSandbox(
        {
            "exit_code": 0,
            "stdout": "started\n",
            "stderr": "",
            "session_id": "bg-42",
            "duration_ms": 3,
        }
    )
    res = await TOOL.run(
        ShellExecArgs(command="python3 -m http.server", background=True),
        _make_ctx(tmp_path, sb),
    )
    assert res.ok is True
    assert isinstance(res.output, dict)
    assert res.output["background"] is True
    assert res.output["session_id"] == "bg-42"


async def test_shell_exec_timeout_raises_and_maps_via_executor(tmp_path: Path) -> None:
    sb = _StubSandbox({"timed_out": True, "stdout": "", "stderr": "", "exit_code": -1})
    ctx = _make_ctx(tmp_path, sb)
    with pytest.raises(ToolTimeout):
        await TOOL.run(ShellExecArgs(command="sleep 10", timeout_s=2), ctx)

    reg = ToolRegistry()
    reg.register(ShellExecTool())
    executor = ToolExecutor(reg)
    exec_res = await executor.execute(
        "shell_exec", {"command": "sleep 10", "timeout_s": 2}, ctx
    )
    assert exec_res.ok is False
    assert exec_res.error is not None
    assert exec_res.error.code == ErrorCode.TOOL_TIMEOUT


async def test_shell_exec_large_output_truncated_and_offloaded(tmp_path: Path) -> None:
    huge = "A" * (MAX_TOOL_OUTPUT_BYTES + 8192)
    sb = _StubSandbox({"exit_code": 0, "stdout": huge, "stderr": "", "duration_ms": 20})
    res = await TOOL.run(ShellExecArgs(command="cat big.log"), _make_ctx(tmp_path, sb))
    assert res.ok is True
    assert isinstance(res.output, dict)
    assert res.output["truncated"] is True
    offload_rel = res.output["offload_path"]
    assert isinstance(offload_rel, str)
    assert (tmp_path / offload_rel).is_file()
    assert len(str(res.output["stdout"]).encode("utf-8")) <= MAX_TOOL_OUTPUT_BYTES


async def test_shell_exec_policy_denied_and_needs_approval(tmp_path: Path) -> None:
    sb = _StubSandbox({"exit_code": 0, "stdout": "", "stderr": ""})
    ctx = _make_ctx(tmp_path, sb)
    with pytest.raises(PolicyDenied) as deny_info:
        await TOOL.run(ShellExecArgs(command="rm -rf /"), ctx)
    assert deny_info.value.code == ErrorCode.TOOL_POLICY_DENIED

    with pytest.raises(NeedsApproval) as approval_info:
        await TOOL.run(ShellExecArgs(command="sudo apt-get update"), ctx)
    assert approval_info.value.code == ErrorCode.TOOL_NEEDS_APPROVAL
    assert sb.calls == []
