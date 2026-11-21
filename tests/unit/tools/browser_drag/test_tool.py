"""Unit tests for packages/tools/browser_drag/tool.py."""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import pytest

from packages.tools.base import SandboxPort, ToolContext
from packages.tools.browser_drag import BrowserDragTool
from packages.tools.errors import ToolArgumentError


class _FakeSandbox:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail

    async def browser(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
        if self.fail:
            return {"failed": True, "error": "target not droppable"}
        return {"ok": True, **payload}


async def test_browser_drag_succeeds_and_reports_failure(tmp_path: Path) -> None:
    """Drags between distinct indices and raises ToolArgumentError on failure."""
    tool = BrowserDragTool()
    res = await tool.run(
        {"from_index": 0, "to_index": 3},
        ToolContext(
            task_id="t1",
            workspace_dir=tmp_path,
            sandbox=cast(SandboxPort, _FakeSandbox()),
        ),
    )
    assert res.ok is True

    with pytest.raises(ToolArgumentError):
        await tool.run(
            {"from_index": 0, "to_index": 3},
            ToolContext(
                task_id="t1",
                workspace_dir=tmp_path,
                sandbox=cast(SandboxPort, _FakeSandbox(fail=True)),
            ),
        )
