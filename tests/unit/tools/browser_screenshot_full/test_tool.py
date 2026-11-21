"""Unit tests for packages/tools/browser_screenshot_full/tool.py."""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import pytest

from packages.tools.base import SandboxPort, ToolContext
from packages.tools.browser_screenshot_full import BrowserScreenshotFullTool
from packages.tools.errors import ToolArgumentError


class _FakeSandbox:
    def __init__(self, *, size_bytes: int = 2048) -> None:
        self.size_bytes = size_bytes

    async def browser(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
        Path(payload["save_path"]).write_bytes(b"\x89PNG\r\n\x1a\n")  # noqa: ASYNC240
        return {"size_bytes": self.size_bytes, "stitched": True}


async def test_browser_screenshot_full_saves_and_enforces_size_limit(
    tmp_path: Path,
) -> None:
    """Saves stitched full-page screenshot and rejects oversized images."""
    tool = BrowserScreenshotFullTool()
    res = await tool.run(
        {"save_path": "page.png"},
        ToolContext(
            task_id="t1",
            workspace_dir=tmp_path,
            sandbox=cast(SandboxPort, _FakeSandbox(size_bytes=4096)),
        ),
    )
    assert res.ok is True
    assert isinstance(res.output, dict) and res.output["stitched"] is True

    with pytest.raises(ToolArgumentError, match="10MB"):
        await tool.run(
            {"save_path": "huge.png"},
            ToolContext(
                task_id="t1",
                workspace_dir=tmp_path,
                sandbox=cast(SandboxPort, _FakeSandbox(size_bytes=20_000_000)),
            ),
        )
