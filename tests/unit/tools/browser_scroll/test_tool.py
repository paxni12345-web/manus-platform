"""Unit tests for `packages.tools.browser_scroll`.

Callers: Pytest unit suite for Batch B23 browser tools.
Constraints: Tests 4 scroll directions, element scroll, and at_bottom detection.
"""

from __future__ import annotations

from typing import Any, cast

import pytest

from packages.tools.base import SandboxPort, ToolContext
from packages.tools.browser_scroll import (
    BrowserScrollArgs,
    BrowserScrollTool,
    build_tool,
)


class _FakeSandbox:
    task_id = "task-scroll-1"

    def __init__(self, response: dict[str, Any] | None = None) -> None:
        self.response: dict[str, Any] = response or {
            "ok": True,
            "url": "https://example.com/feed",
            "title": "Feed",
            "scroll_x": 0,
            "scroll_y": 600,
            "scroll_height": 2000,
            "viewport_height": 800,
        }
        self.calls: list[tuple[str, dict[str, Any] | None]] = []

    async def browser(
        self,
        action: str,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self.calls.append((action, payload))
        return dict(self.response)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("direction", "amount", "expected_dx", "expected_dy"),
    [
        ("down", 600, 0, 600),
        ("up", 400, 0, -400),
        ("right", 300, 300, 0),
        ("left", 250, -250, 0),
    ],
)
async def test_scroll_four_directions_and_element_index(
    direction: str,
    amount: int,
    expected_dx: int,
    expected_dy: int,
) -> None:
    sandbox = _FakeSandbox()
    ctx = ToolContext(task_id="t1", step_id="s1", sandbox=cast(SandboxPort, sandbox))
    tool = BrowserScrollTool()

    res = await tool.run(
        {"direction": direction, "amount": amount, "index": 2},
        ctx,
    )
    assert res.ok is True
    assert isinstance(res.output, dict)
    assert res.output["delta_x"] == expected_dx
    assert res.output["delta_y"] == expected_dy
    assert res.output["index"] == 2
    assert res.output["at_bottom"] is False
    assert '<tool_result untrusted="true"' in res.output["content"]


@pytest.mark.asyncio
async def test_scroll_detects_at_bottom_boundary() -> None:
    sandbox = _FakeSandbox(
        response={
            "ok": True,
            "url": "https://example.com/feed",
            "title": "Feed",
            "scroll_x": 0,
            "scroll_y": 1200,
            "scroll_height": 2000,
            "viewport_height": 800,
        }
    )
    ctx = ToolContext(task_id="t1", step_id="s1", sandbox=cast(SandboxPort, sandbox))
    tool = build_tool()

    res = await tool.run(BrowserScrollArgs(direction="down", amount=800), ctx)
    assert res.ok is True
    assert isinstance(res.output, dict)
    assert res.output["at_bottom"] is True
