"""Unit tests for ext2 tool `image_ocr_th`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.media.image_ocr_th import ImageOcrThArgs, ImageOcrThTool


async def test_image_ocr_th_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = ImageOcrThTool()
    spec = tool.spec()
    assert spec.name == "image_ocr_th"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = ImageOcrThArgs
    res = await tool.run(
        args_cls(input_path="clip.mp4", output_path="out.mp4", start_s=0.0, end_s=5.0),
        ctx,
    )
    assert res.ok is True
