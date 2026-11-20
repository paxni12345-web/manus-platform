"""Unit tests for packages/tools/python_exec/tool.py (stdout, timeout, plot files)."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.contracts.common import JsonDict, TaskId
from packages.contracts.events.base import EventType
from packages.tools.base import ToolContext
from packages.tools.errors import ToolTimeout
from packages.tools.python_exec import PythonExecTool, build_tool


class _FakeEmitter:
    def __init__(self) -> None:
        self.events: list[tuple[TaskId, EventType, JsonDict]] = []

    async def emit(
        self, task_id: TaskId, event_type: EventType, payload: JsonDict
    ) -> None:
        self.events.append((task_id, event_type, payload))


class _FakeSandbox:
    def __init__(self, response: JsonDict) -> None:
        self.response = response
        self.calls: list[tuple[str, str, int]] = []

    async def python_exec(
        self, code: str, *, cwd: str = "/workspace", timeout_s: int = 60
    ) -> JsonDict:
        self.calls.append((code, cwd, timeout_s))
        return dict(self.response)


@pytest.mark.asyncio
async def test_python_exec_captures_stdout_traceback_and_plot_artifacts(
    tmp_workspace: Path,
) -> None:
    """Captures stdout/stderr and attaches generated matplotlib plot FileRef."""
    plot_file = tmp_workspace / "charts" / "revenue.png"
    plot_file.parent.mkdir(parents=True, exist_ok=True)
    plot_file.write_bytes(b"\x89PNG\r\n\x1a\nfake-png-bytes")

    sandbox = _FakeSandbox(
        {
            "exit_code": 0,
            "stdout": "computed mean=42.5\n",
            "stderr": "",
            "timed_out": False,
            "artifacts": ["charts/revenue.png"],
        }
    )
    emitter = _FakeEmitter()
    ctx = ToolContext(
        task_id="task_py1",
        step_id="step_py1",
        sandbox=sandbox,  # type: ignore[arg-type]
        event_emitter=emitter,
        workspace_dir=tmp_workspace,
    )
    tool = build_tool()
    args = tool.validate_args(
        {"code": "import matplotlib; print('computed mean=42.5')"}
    )
    result = await tool.run(args, ctx)

    assert result.ok is True
    assert isinstance(result.output, dict)
    assert result.output["exit_code"] == 0
    assert "computed mean=42.5" in result.output["stdout"]
    assert result.output["artifacts"] == ["charts/revenue.png"]
    assert len(result.artifacts) == 1
    assert result.artifacts[0].path == "charts/revenue.png"
    assert result.artifacts[0].mime == "image/png"
    assert result.artifacts[0].size == len(b"\x89PNG\r\n\x1a\nfake-png-bytes")
    event_types = [ev[1] for ev in emitter.events]
    assert EventType.terminal_output in event_types
    assert EventType.file_created in event_types


@pytest.mark.asyncio
async def test_python_exec_preserves_traceback_and_raises_on_timeout() -> None:
    """Returns stderr traceback on non-zero exit and raises ToolTimeout on timeout."""
    tb_sandbox = _FakeSandbox(
        {
            "exit_code": 1,
            "stdout": "",
            "stderr": (
                "Traceback (most recent call last):\n"
                "ZeroDivisionError: division by zero"
            ),
            "timed_out": False,
            "artifacts": [],
        }
    )
    tool = PythonExecTool()
    res = await tool.run(
        tool.validate_args({"code": "1 / 0", "timeout_s": 15}),
        ToolContext(task_id="task_py2", sandbox=tb_sandbox),  # type: ignore[arg-type]
    )
    assert res.ok is True
    assert isinstance(res.output, dict)
    assert res.output["exit_code"] == 1
    assert "ZeroDivisionError" in res.output["stderr"]

    timeout_sandbox = _FakeSandbox(
        {
            "exit_code": -1,
            "stdout": "",
            "stderr": "Timed out",
            "timed_out": True,
            "artifacts": [],
        }
    )
    with pytest.raises(ToolTimeout) as exc_info:
        await tool.run(
            tool.validate_args({"code": "while True: pass", "timeout_s": 5}),
            ToolContext(task_id="task_py3", sandbox=timeout_sandbox),  # type: ignore[arg-type]
        )
    assert exc_info.value.timeout_s == 5
