"""Unit tests for `packages.tools.browser_click`.

Callers: Pytest unit suite for Batch B23 browser tools.
Constraints: Tests index/coordinate click, stale/range errors, and navigation.
"""

from __future__ import annotations

from typing import Any, cast

import pytest

from packages.tools.base import SandboxPort, ToolContext
from packages.tools.browser_click import BrowserClickArgs, BrowserClickTool, build_tool
from packages.tools.errors import ToolArgumentError


class _FakeSandbox:
    task_id = "task-click-1"

    def __init__(self, response: dict[str, Any] | None = None) -> None:
        self.response: dict[str, Any] = response or {
            "ok": True,
            "url": "https://example.com/page",
            "title": "Page",
            "elements": [{"index": 0, "tag": "button", "text": "Save"}],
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
async def test_click_by_index_and_coordinates() -> None:
    sandbox = _FakeSandbox()
    ctx = ToolContext(
        task_id="t1",
        step_id="s1",
        sandbox=cast(SandboxPort, sandbox),
        extra={
            "browser_snapshot": {
                "url": "https://example.com/page",
                "elements": [
                    {"index": 0, "tag": "button", "selector": "#save-btn"},
                ],
                "stale": False,
            }
        },
    )
    tool = BrowserClickTool()

    res_idx = await tool.run(BrowserClickArgs(index=0), ctx)
    assert res_idx.ok is True
    assert isinstance(res_idx.output, dict)
    assert res_idx.output["clicked_index"] == 0
    assert '<tool_result untrusted="true"' in res_idx.output["content"]
    assert sandbox.calls[0][1] is not None
    assert sandbox.calls[0][1]["selector"] == "#save-btn"

    res_xy = await tool.run(
        {"x": 120, "y": 340, "button": "right", "double": True},
        ctx,
    )
    assert res_xy.ok is True
    assert isinstance(res_xy.output, dict)
    assert res_xy.output["coordinates"] == {"x": 120, "y": 340}
    assert res_xy.output["button"] == "right"
    assert res_xy.output["double"] is True


@pytest.mark.asyncio
async def test_click_out_of_range_index_raises_error() -> None:
    sandbox = _FakeSandbox()
    ctx = ToolContext(
        task_id="t1",
        step_id="s1",
        sandbox=cast(SandboxPort, sandbox),
        extra={
            "browser_snapshot": {
                "url": "https://example.com/page",
                "elements": [{"index": 0, "tag": "a"}],
                "stale": False,
            }
        },
    )
    tool = build_tool()

    with pytest.raises(ToolArgumentError, match="out of range"):
        await tool.run({"index": 3}, ctx)


@pytest.mark.asyncio
async def test_click_stale_snapshot_requires_browser_view() -> None:
    sandbox = _FakeSandbox()
    ctx = ToolContext(
        task_id="t1",
        step_id="s1",
        sandbox=cast(SandboxPort, sandbox),
        extra={
            "browser_snapshot": {
                "url": "https://example.com/page",
                "elements": [{"index": 0, "tag": "a"}],
                "stale": True,
            }
        },
    )
    tool = build_tool()

    with pytest.raises(ToolArgumentError, match="stale"):
        await tool.run({"index": 0}, ctx)


@pytest.mark.asyncio
async def test_click_navigation_marks_snapshot_when_url_changes() -> None:
    sandbox = _FakeSandbox(
        response={
            "ok": True,
            "url": "https://example.com/next-step",
            "title": "Next Step",
            "elements": [],
        }
    )
    ctx = ToolContext(
        task_id="t1",
        step_id="s1",
        sandbox=cast(SandboxPort, sandbox),
        extra={
            "browser_snapshot": {
                "url": "https://example.com/start",
                "elements": [{"index": 0, "tag": "a", "selector": "#next"}],
                "stale": False,
            }
        },
    )
    tool = build_tool()

    res = await tool.run({"index": 0}, ctx)
    assert res.ok is True
    assert isinstance(res.output, dict)
    assert res.output["navigated"] is True
    assert ctx.extra["browser_snapshot"]["stale"] is True
