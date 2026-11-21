"""Unit tests for packages/tools/browser_tabs/tool.py."""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import pytest

from packages.tools.base import SandboxPort, ToolContext
from packages.tools.browser_tabs import BrowserTabsTool
from packages.tools.errors import ToolArgumentError


class _FakeSandbox:
    def __init__(self, *, limit_hit: bool = False) -> None:
        self.limit_hit = limit_hit
        self.calls: list[tuple[str, dict[str, Any]]] = []

    async def browser(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.calls.append((action, payload))
        if self.limit_hit:
            return {"tab_limit_exceeded": True}
        return {
            "active_index": payload.get("index", 1),
            "tabs": [{"index": 0, "title": "Home", "url": "https://a.test"}],
        }


async def test_browser_tabs_switch_new_and_limit_error(tmp_path: Path) -> None:
    """Handles tab actions and raises ToolArgumentError when tab limit > 8."""
    tool = BrowserTabsTool()
    sb = _FakeSandbox()
    ctx = ToolContext(
        task_id="t1", workspace_dir=tmp_path, sandbox=cast(SandboxPort, sb)
    )

    res = await tool.run({"action": "switch", "index": 0}, ctx)
    assert res.ok is True
    assert sb.calls[0][1]["action"] == "switch"

    ctx_lim = ToolContext(
        task_id="t1",
        workspace_dir=tmp_path,
        sandbox=cast(SandboxPort, _FakeSandbox(limit_hit=True)),
    )
    with pytest.raises(ToolArgumentError):
        await tool.run({"action": "new", "url": "https://b.test"}, ctx_lim)
