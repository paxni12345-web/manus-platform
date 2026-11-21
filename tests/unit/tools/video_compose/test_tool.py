"""Unit tests for packages/tools/video_compose/tool.py."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import pytest

from packages.contracts.common import new_task_id
from packages.contracts.errors import ErrorCode
from packages.tools.base import ToolContext
from packages.tools.video_compose import VideoComposeArgs, VideoComposeTool


class _FakeFfmpegProc:
    def __init__(self, *, timeout: bool = False) -> None:
        self.returncode = 0
        self._timeout = timeout
        self.killed = False

    def communicate(self, timeout: int | None = None) -> tuple[bytes, bytes]:
        if self._timeout and not self.killed:
            raise subprocess.TimeoutExpired(cmd="ffmpeg", timeout=timeout or 1)
        return b"", b""

    def kill(self) -> None:
        self.killed = True


@pytest.mark.asyncio
async def test_video_compose_duration_and_timeout(tmp_path: Path) -> None:
    (tmp_path / "s1.png").write_bytes(b"\x89PNG")
    (tmp_path / "s2.png").write_bytes(b"\x89PNG")
    ctx = ToolContext(task_id=new_task_id(), workspace_dir=tmp_path)

    def ok_popen(cmd: list[str], **_kwargs: Any) -> _FakeFfmpegProc:
        assert "veryfast" in cmd
        Path(cmd[-1]).write_bytes(b"MP4-DATA")
        return _FakeFfmpegProc()

    tool = VideoComposeTool(popen_factory=ok_popen)  # type: ignore[arg-type]
    args = VideoComposeArgs.model_validate(
        {
            "path": "out/video.mp4",
            "spec": {
                "clips": [
                    {"path": "s1.png", "duration_s": 2.5},
                    {"path": "s2.png", "duration_s": 3.5},
                ]
            },
        }
    )
    res = await tool.run(args, ctx)
    assert res.ok is True
    assert isinstance(res.output, dict)
    assert res.output["duration_s"] == 6.0

    def slow_popen(_cmd: list[str], **_kwargs: Any) -> _FakeFfmpegProc:
        return _FakeFfmpegProc(timeout=True)

    tool_to = VideoComposeTool(timeout_s=1, popen_factory=slow_popen)  # type: ignore[arg-type]
    res_to = await tool_to.run(args, ctx)
    assert res_to.ok is False
    assert res_to.error is not None
    assert res_to.error.code == ErrorCode.TOOL_TIMEOUT
