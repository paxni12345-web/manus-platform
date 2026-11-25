"""Unit tests for packages.tools.ext2.sandbox_runner."""

from __future__ import annotations

import asyncio
from typing import Any

import pytest

from packages.contracts.common import JsonDict
from packages.tools.base import ToolContext
from packages.tools.errors import SandboxUnavailable, ToolTimeout
from packages.tools.ext2.sandbox_runner import run_in_sandbox


class _FakeSandbox:
    def __init__(self, delay_s: float = 0.0, exit_code: int = 0) -> None:
        self._delay_s = delay_s
        self._exit_code = exit_code
        self.killed_sessions: list[str] = []

    @property
    def task_id(self) -> str:
        return "t1"

    async def exec_shell(
        self,
        command: str,
        *,
        cwd: str = "/workspace",
        timeout_s: int = 60,
        env: dict[str, str] | None = None,
        background: bool = False,
        session_id: str | None = None,
    ) -> JsonDict:
        if self._delay_s > 0:
            await asyncio.sleep(self._delay_s)
        return {"exit_code": self._exit_code, "stdout": "done", "stderr": ""}

    async def kill_session(self, session_id: str) -> JsonDict:
        self.killed_sessions.append(session_id)
        return {"ok": True}

    async def read_file(
        self, path: str, *, start_line: int = 1, end_line: int | None = None
    ) -> JsonDict:
        return {}

    async def write_file(
        self, path: str, content: str, *, create_dirs: bool = True
    ) -> JsonDict:
        return {}

    async def python_exec(
        self, code: str, *, cwd: str = "/workspace", timeout_s: int = 60
    ) -> JsonDict:
        return {}

    async def browser(
        self, action: str, payload: dict[str, Any] | None = None
    ) -> JsonDict:
        return {}

    async def write_stdin(self, session_id: str, data: str) -> JsonDict:
        return {}

    async def list_ports(self) -> list[JsonDict]:
        return []

    async def request(
        self,
        method: str,
        path: str,
        *,
        json_body: Any = None,
        params: dict[str, Any] | None = None,
        idempotent: bool = False,
        timeout_s: float | None = None,
    ) -> JsonDict:
        return {}


@pytest.mark.asyncio
async def test_run_in_sandbox_requires_sandbox() -> None:
    ctx = ToolContext(task_id="t1", sandbox=None)
    with pytest.raises(SandboxUnavailable):
        await run_in_sandbox(ctx, "echo hi")


@pytest.mark.asyncio
async def test_run_in_sandbox_timeout_kills_session() -> None:
    sb = _FakeSandbox(delay_s=0.5)
    ctx = ToolContext(task_id="t1", sandbox=sb)
    with pytest.raises(ToolTimeout, match="timed out"):
        await run_in_sandbox(ctx, "sleep 10", timeout_s=0, session_id="sess-1")
    assert sb.killed_sessions == ["sess-1"]


@pytest.mark.asyncio
async def test_run_in_sandbox_success() -> None:
    sb = _FakeSandbox(delay_s=0.0, exit_code=0)
    ctx = ToolContext(task_id="t1", sandbox=sb)
    res = await run_in_sandbox(ctx, "echo hi")
    assert res.ok is True
    assert res.stdout == "done"
