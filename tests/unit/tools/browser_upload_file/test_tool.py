"""Unit tests for packages/tools/browser_upload_file/tool.py."""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import pytest

from packages.tools.base import SandboxPort, ToolContext
from packages.tools.browser_upload_file import BrowserUploadFileTool
from packages.tools.errors import ToolArgumentError


class _FakeSandbox:
    async def browser(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
        return {"ok": True, "action": action, **payload}


async def test_browser_upload_file_validates_path_and_input_type(
    tmp_path: Path,
) -> None:
    """Uploads valid workspace file and rejects traversal or non-file inputs."""
    f = tmp_path / "data.csv"
    f.write_text("a,b\n1,2\n", encoding="utf-8")
    tool = BrowserUploadFileTool()
    ctx = ToolContext(
        task_id="t1",
        workspace_dir=tmp_path,
        sandbox=cast(SandboxPort, _FakeSandbox()),
        extra={
            "browser_snapshot": {
                "elements": [
                    {"tag": "input", "type": "file"},
                    {"tag": "input", "type": "text"},
                ]
            }
        },
    )

    res = await tool.run({"index": 0, "path": "/workspace/data.csv"}, ctx)
    assert res.ok is True

    with pytest.raises(ToolArgumentError):
        await tool.run({"index": 0, "path": "../../etc/passwd"}, ctx)

    with pytest.raises(ToolArgumentError):
        await tool.run({"index": 1, "path": "data.csv"}, ctx)
