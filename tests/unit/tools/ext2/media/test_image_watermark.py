"""Unit tests for ext2 tool `image_watermark`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.media.image_watermark import (
    ImageWatermarkArgs,
    ImageWatermarkTool,
)


async def test_image_watermark_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = ImageWatermarkTool()
    spec = tool.spec()
    assert spec.name == "image_watermark"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = ImageWatermarkArgs
    res = await tool.run(
        args_cls(input_path="clip.mp4", output_path="out.mp4", start_s=0.0, end_s=5.0),
        ctx,
    )
    assert res.ok is True
