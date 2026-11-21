"""Unit tests for packages/tools/request_takeover/tool.py."""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

from packages.tools.base import SandboxPort, ToolContext
from packages.tools.request_takeover import RequestTakeoverTool


class _FakeSandbox:
    def __init__(self, status: str) -> None:
        self.status = status

    async def browser(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
        return {"status": self.status, **payload}


async def test_request_takeover_waiting_released_and_expired(tmp_path: Path) -> None:
    """Covers waiting_user pause, released resume, and expired timeout."""
    tool = RequestTakeoverTool()

    ctx_wait = ToolContext(
        task_id="t1",
        workspace_dir=tmp_path,
        sandbox=cast(SandboxPort, _FakeSandbox("waiting_user")),
    )
    r_wait = await tool.run({"reason": "captcha", "message": "Solve CAPTCHA"}, ctx_wait)
    assert r_wait.ok is True and ctx_wait.extra["task_status"] == "waiting_user"
    assert r_wait.pause_signal is not None
    assert r_wait.pause_signal.reason == "takeover_required"

    ctx_rel = ToolContext(
        task_id="t1",
        workspace_dir=tmp_path,
        sandbox=cast(SandboxPort, _FakeSandbox("released")),
    )
    r_rel = await tool.run({"reason": "login", "message": "Log in"}, ctx_rel)
    assert r_rel.ok is True
    assert isinstance(r_rel.output, dict) and r_rel.output["task_status"] == "resumed"

    ctx_exp = ToolContext(
        task_id="t1",
        workspace_dir=tmp_path,
        sandbox=cast(SandboxPort, _FakeSandbox("expired")),
    )
    r_exp = await tool.run(
        {"reason": "2fa", "message": "Enter OTP", "timeout_s": 30}, ctx_exp
    )
    assert r_exp.ok is False
    assert r_exp.error is not None and r_exp.error.message == "takeover_expired"
