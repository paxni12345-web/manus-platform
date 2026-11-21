"""Unit tests for packages/tools/browser_select_option/tool.py."""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import pytest

from packages.tools.base import SandboxPort, ToolContext
from packages.tools.browser_select_option import BrowserSelectOptionTool
from packages.tools.errors import ToolArgumentError


class _FakeSandbox:
    def __init__(self, *, missing: bool = False) -> None:
        self.missing = missing

    async def browser(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
        if self.missing:
            return {"option_not_found": True, "available_options": ["th", "en"]}
        return {"selected": payload.get("value") or payload.get("label")}


async def test_browser_select_option_success_and_missing_option(
    tmp_path: Path,
) -> None:
    """Selects valid option and reports available options when missing."""
    tool = BrowserSelectOptionTool()
    res = await tool.run(
        {"index": 2, "value": "th"},
        ToolContext(
            task_id="t1",
            workspace_dir=tmp_path,
            sandbox=cast(SandboxPort, _FakeSandbox()),
        ),
    )
    assert res.ok is True and "th" in str(res.output)

    with pytest.raises(ToolArgumentError, match="available options"):
        await tool.run(
            {"index": 2, "value": "jp"},
            ToolContext(
                task_id="t1",
                workspace_dir=tmp_path,
                sandbox=cast(SandboxPort, _FakeSandbox(missing=True)),
            ),
        )
