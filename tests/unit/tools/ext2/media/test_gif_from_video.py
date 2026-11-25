"""Unit tests for ext2 tool `gif_from_video`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.media.gif_from_video import GifFromVideoArgs, GifFromVideoTool


async def test_gif_from_video_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = GifFromVideoTool()
    spec = tool.spec()
    assert spec.name == "gif_from_video"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = GifFromVideoArgs
    res = await tool.run(
        args_cls(input_path="clip.mp4", output_path="out.mp4", start_s=0.0, end_s=5.0),
        ctx,
    )
    assert res.ok is True
