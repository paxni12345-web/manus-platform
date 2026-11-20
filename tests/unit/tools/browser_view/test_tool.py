"""Unit tests for `packages.tools.browser_view`.

Callers: Pytest unit suite for Batch B23 browser tools.
Constraints: Verifies element indexing, max_elements cap, and frame events.
"""

from __future__ import annotations

from typing import Any, cast

import pytest

from packages.contracts.events.base import EventType
from packages.tools.base import SandboxPort, ToolContext
from packages.tools.browser_view import (
    TOOL_READ_ONLY,
    BrowserViewArgs,
    BrowserViewTool,
    build_tool,
)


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
    task_id = "task-view-1"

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
async def test_view_consistent_indices_and_screenshot_event() -> None:
    elements = [
        {"tag": "A", "text": "Home", "selector": "#home", "href": "/home"},
        {"tag": "INPUT", "text": "", "selector": "#q", "type": "search"},
        {"tag": "BUTTON", "text": "Search", "selector": "#go"},
    ]
    sandbox = _FakeSandbox(
        {
            "url": "https://example.com/search",
            "title": "Search Page",
            "elements": elements,
            "screenshot_b64": "c2NyZWVuc2hvdC1kYXRh",
        }
    )
    emitter = _FakeEmitter()
    ctx = ToolContext(
        task_id="t1",
        step_id="s1",
        sandbox=cast(SandboxPort, sandbox),
        event_emitter=emitter,
    )
    tool = BrowserViewTool()

    res1 = await tool.run(
        BrowserViewArgs(include_screenshot=True, max_elements=10), ctx
    )
    res2 = await tool.run({"include_screenshot": True, "max_elements": 10}, ctx)

    assert TOOL_READ_ONLY is True
    assert res1.ok is True
    assert isinstance(res1.output, dict)
    assert isinstance(res2.output, dict)
    assert [el["index"] for el in res1.output["elements"]] == [0, 1, 2]
    assert res1.output["elements"] == res2.output["elements"]
    assert '<tool_result untrusted="true"' in res1.output["content"]
    assert len(emitter.events) == 2
    assert emitter.events[0][1] == EventType.browser_frame
    assert emitter.events[0][2]["image_ref"].startswith("data:image/jpeg;base64,")


@pytest.mark.asyncio
async def test_view_enforces_max_elements_cap() -> None:
    many_elements = [
        {"tag": "button", "text": f"Btn {i}", "selector": f"#b{i}"} for i in range(25)
    ]
    sandbox = _FakeSandbox(
        {
            "url": "https://example.com/many",
            "title": "Many Buttons",
            "elements": many_elements,
            "screenshot_b64": "abc",
        }
    )
    ctx = ToolContext(task_id="t1", step_id="s1", sandbox=cast(SandboxPort, sandbox))
    tool = build_tool()

    result = await tool.run({"include_screenshot": False, "max_elements": 5}, ctx)
    assert result.ok is True
    assert isinstance(result.output, dict)
    assert result.output["element_count"] == 5
    assert len(result.output["elements"]) == 5
    assert result.output["screenshot_b64"] is None


@pytest.mark.asyncio
async def test_view_handles_empty_page() -> None:
    sandbox = _FakeSandbox({"url": "about:blank", "title": "", "elements": []})
    ctx = ToolContext(task_id="t1", step_id="s1", sandbox=cast(SandboxPort, sandbox))
    tool = build_tool()

    result = await tool.run({}, ctx)
    assert result.ok is True
    assert isinstance(result.output, dict)
    assert result.output["elements"] == []
    assert "No interactive elements found." in result.output["content"]
