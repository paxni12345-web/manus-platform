"""Unit tests for ext2 tool `audio_normalize`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.media.audio_normalize import (
    AudioNormalizeArgs,
    AudioNormalizeTool,
)


async def test_audio_normalize_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = AudioNormalizeTool()
    spec = tool.spec()
    assert spec.name == "audio_normalize"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = AudioNormalizeArgs
    res = await tool.run(
        args_cls(input_path="clip.mp4", output_path="out.mp4", start_s=0.0, end_s=5.0),
        ctx,
    )
    assert res.ok is True
