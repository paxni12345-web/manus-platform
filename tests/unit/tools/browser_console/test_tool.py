"""Unit tests for `packages.tools.browser_console`.

Callers: Pytest unit suite for Batch B23 browser tools.
Constraints: Tests JS evaluation, exception handling, logs, and truncation.
"""

from __future__ import annotations

from typing import Any, cast

import pytest

from packages.tools.base import SandboxPort, ToolContext
from packages.tools.browser_console import (
    BrowserConsoleArgs,
    BrowserConsoleTool,
    build_tool,
)
from packages.tools.errors import ToolTimeout


class _FakeSandbox:
    task_id = "task-console-1"

    def __init__(self, response: dict[str, Any]) -> None:
        self.response = response
        self.calls: list[tuple[str, dict[str, Any] | None]] = []

    async def browser(
        self,
        action: str,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self.calls.append((action, payload))
        return dict(self.response)


@pytest.mark.asyncio
async def test_console_evaluates_js_and_wraps_output() -> None:
    sandbox = _FakeSandbox(
        {
            "ok": True,
            "url": "https://example.com/app",
            "result": {"count": 3, "items": ["a", "b", "c"]},
            "logs": ["loaded app"],
            "console_errors": [],
        }
    )
    ctx = ToolContext(task_id="t1", step_id="s1", sandbox=cast(SandboxPort, sandbox))
    tool = BrowserConsoleTool()

    res = await tool.run(
        BrowserConsoleArgs(
            script="(() => ({count: 3, items: ['a','b','c']}))()",
            timeout_s=5,
        ),
        ctx,
    )
    assert res.ok is True
    assert isinstance(res.output, dict)
    assert res.output["result"] == {"count": 3, "items": ["a", "b", "c"]}
    assert res.output["logs"] == ["loaded app"]
    assert res.output["truncated"] is False
    assert '<tool_result untrusted="true"' in res.output["content"]


@pytest.mark.asyncio
async def test_console_handles_js_exception_cleanly() -> None:
    sandbox = _FakeSandbox(
        {
            "ok": False,
            "url": "https://example.com/app",
            "error": "ReferenceError: missingVar is not defined",
            "console_errors": ["Uncaught ReferenceError: missingVar is not defined"],
        }
    )
    ctx = ToolContext(task_id="t1", step_id="s1", sandbox=cast(SandboxPort, sandbox))
    tool = build_tool()

    res = await tool.run({"script": "missingVar()"}, ctx)
    assert res.ok is False
    assert res.error is not None
    assert "ReferenceError" in res.error.message
    assert isinstance(res.output, dict)
    assert len(res.output["console_errors"]) == 1


@pytest.mark.asyncio
async def test_console_truncates_oversized_result() -> None:
    huge = "x" * 500
    sandbox = _FakeSandbox(
        {
            "ok": True,
            "url": "https://example.com/app",
            "result": huge,
        }
    )
    ctx = ToolContext(task_id="t1", step_id="s1", sandbox=cast(SandboxPort, sandbox))
    tool = BrowserConsoleTool(max_output_chars=100)

    res = await tool.run({"script": "'x'.repeat(500)"}, ctx)
    assert res.ok is True
    assert isinstance(res.output, dict)
    assert res.output["truncated"] is True
    assert res.output["serialized"].endswith("...[truncated]")


@pytest.mark.asyncio
async def test_console_timeout_raises_tool_timeout() -> None:
    sandbox = _FakeSandbox({"timed_out": True})
    ctx = ToolContext(task_id="t1", step_id="s1", sandbox=cast(SandboxPort, sandbox))
    tool = build_tool()

    with pytest.raises(ToolTimeout):
        await tool.run({"script": "while(true){}", "timeout_s": 2}, ctx)
