"""Unit tests for packages/tools/browser_download_wait/tool.py."""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import pytest

from packages.tools.base import SandboxPort, ToolContext
from packages.tools.browser_download_wait import BrowserDownloadWaitTool
from packages.tools.errors import PolicyDenied, ToolTimeout


class _FakeSandbox:
    def __init__(self, filename: str = "", *, timed_out: bool = False) -> None:
        self.filename = filename
        self.timed_out = timed_out

    async def browser(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
        if self.timed_out:
            return {"timed_out": True}
        return {"filename": self.filename}


async def test_browser_download_wait_accepts_safe_quarantines_exe_and_timeout(
    tmp_path: Path,
) -> None:
    """Accepts safe file, quarantines blocked extension, and raises ToolTimeout."""
    dl_dir = tmp_path / "downloads"
    dl_dir.mkdir()
    (dl_dir / "report.csv").write_text("a,b\n1,2\n", encoding="utf-8")
    (dl_dir / "bad.exe").write_bytes(b"MZ")

    tool = BrowserDownloadWaitTool()
    res = await tool.run(
        {"timeout_s": 5},
        ToolContext(
            task_id="t1",
            workspace_dir=tmp_path,
            sandbox=cast(SandboxPort, _FakeSandbox("report.csv")),
        ),
    )
    assert res.ok is True and "report.csv" in str(res.output)

    with pytest.raises(PolicyDenied):
        await tool.run(
            {"timeout_s": 5},
            ToolContext(
                task_id="t1",
                workspace_dir=tmp_path,
                sandbox=cast(SandboxPort, _FakeSandbox("bad.exe")),
            ),
        )

    with pytest.raises(ToolTimeout):
        await tool.run(
            {"timeout_s": 1},
            ToolContext(
                task_id="t1",
                workspace_dir=tmp_path,
                sandbox=cast(SandboxPort, _FakeSandbox(timed_out=True)),
            ),
        )
