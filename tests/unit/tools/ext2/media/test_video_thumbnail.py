"""Unit tests for ext2 tool `video_thumbnail`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.media.video_thumbnail import (
    VideoThumbnailArgs,
    VideoThumbnailTool,
)


async def test_video_thumbnail_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = VideoThumbnailTool()
    spec = tool.spec()
    assert spec.name == "video_thumbnail"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = VideoThumbnailArgs
    res = await tool.run(
        args_cls(input_path="clip.mp4", output_path="out.mp4", start_s=0.0, end_s=5.0),
        ctx,
    )
    assert res.ok is True
