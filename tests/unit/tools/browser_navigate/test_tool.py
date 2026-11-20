"""Unit tests for `packages.tools.browser_navigate`.

Callers: Pytest unit suite for Batch B23 browser tools.
Constraints: Offline deterministic tests using fake sandbox port and DNS resolver.
"""

from __future__ import annotations

from typing import Any, cast

import pytest

from packages.contracts.events.base import EventType
from packages.tools.base import SandboxPort, ToolContext
from packages.tools.browser_navigate import (
    TOOL_NAME,
    BrowserNavigateArgs,
    BrowserNavigateTool,
    build_tool,
)
from packages.tools.errors import PolicyDenied, ToolArgumentError, ToolTimeout


class _FakeEmitter:
    def __init__(self) -> None:
        self.events: list[tuple[str, EventType, dict[str, Any]]] = []

    async def emit(
        self,
        task_id: Any,
        event_type: EventType,
        payload: dict[str, Any],
    ) -> None:
        self.events.append((str(task_id), event_type, payload))


class _FakeSandbox:
    task_id = "task-nav-1"

    def __init__(self, response: dict[str, Any] | None = None) -> None:
        self.response: dict[str, Any] = response or {
            "ok": True,
            "url": "https://example.com/landing",
            "title": "Example <script> Landing",
            "status": 200,
            "elements": [{"index": 0, "tag": "a", "text": "Docs"}],
            "screenshot_b64": "ZmFrZS1qcGVn",
        }
        self.calls: list[tuple[str, dict[str, Any] | None]] = []

    async def browser(
        self,
        action: str,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self.calls.append((action, payload))
        return dict(self.response)


def _public_resolver(host: str, port: int) -> list[str]:
    if host == "evil-redirect.example.com":
        return ["10.0.0.42"]
    return ["93.184.216.34"]


@pytest.mark.asyncio
async def test_navigate_valid_url_wraps_untrusted_and_emits_frame() -> None:
    tool = BrowserNavigateTool(resolver=_public_resolver)
    sandbox = _FakeSandbox()
    emitter = _FakeEmitter()
    ctx = ToolContext(
        task_id="t1",
        step_id="s1",
        sandbox=cast(SandboxPort, sandbox),
        event_emitter=emitter,
    )

    result = await tool.run(
        {"url": "https://example.com/start", "wait_until": "networkidle"},
        ctx,
    )
    assert result.ok is True
    assert isinstance(result.output, dict)
    assert result.output["url"] == "https://example.com/landing"
    assert result.output["element_count"] == 1
    assert '<tool_result untrusted="true"' in result.output["content"]
    assert sandbox.calls == [
        (
            "navigate",
            {
                "action": "navigate",
                "url": "https://example.com/start",
                "wait_until": "networkidle",
            },
        )
    ]
    assert len(emitter.events) == 1
    assert emitter.events[0][1] == EventType.browser_frame
    assert ctx.extra["browser_snapshot"]["url"] == "https://example.com/landing"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "blocked_url",
    [
        "http://169.254.169.254/latest/meta-data/",
        "http://127.0.0.1:8080/admin",
        "http://localhost/internal",
        "http://192.168.1.10/router",
    ],
)
async def test_navigate_blocks_ssrf_targets(blocked_url: str) -> None:
    tool = BrowserNavigateTool(resolver=_public_resolver)
    sandbox = _FakeSandbox()
    ctx = ToolContext(task_id="t1", step_id="s1", sandbox=cast(SandboxPort, sandbox))

    with pytest.raises(PolicyDenied):
        await tool.run(BrowserNavigateArgs(url=blocked_url), ctx)
    assert sandbox.calls == []


@pytest.mark.asyncio
async def test_navigate_blocks_redirect_to_private_ip() -> None:
    tool = BrowserNavigateTool(resolver=_public_resolver)
    sandbox = _FakeSandbox(
        response={
            "ok": True,
            "url": "http://evil-redirect.example.com/internal",
            "redirect_chain": [
                "https://example.com/start",
                "http://evil-redirect.example.com/internal",
            ],
        }
    )
    ctx = ToolContext(task_id="t1", step_id="s1", sandbox=cast(SandboxPort, sandbox))

    with pytest.raises(PolicyDenied):
        await tool.run({"url": "https://example.com/start"}, ctx)


@pytest.mark.asyncio
async def test_navigate_timeout_raises_tool_timeout() -> None:
    tool = build_tool()
    tool._resolver = _public_resolver
    sandbox = _FakeSandbox(response={"timed_out": True})
    ctx = ToolContext(task_id="t1", step_id="s1", sandbox=cast(SandboxPort, sandbox))

    with pytest.raises(ToolTimeout) as exc_info:
        await tool.run({"url": "https://example.com/slow"}, ctx)
    assert exc_info.value.details.get("tool") == TOOL_NAME


def test_navigate_schema_rejects_non_http_url() -> None:
    tool = build_tool()
    with pytest.raises(ToolArgumentError):
        tool.validate_args({"url": "javascript:alert(1)"})
