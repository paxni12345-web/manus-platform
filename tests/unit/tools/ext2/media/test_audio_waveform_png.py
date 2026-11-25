"""Unit tests for ext2 tool `audio_waveform_png`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.media.audio_waveform_png import (
    AudioWaveformPngArgs,
    AudioWaveformPngTool,
)


async def test_audio_waveform_png_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = AudioWaveformPngTool()
    spec = tool.spec()
    assert spec.name == "audio_waveform_png"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = AudioWaveformPngArgs
    res = await tool.run(
        args_cls(input_path="clip.mp4", output_path="out.mp4", start_s=0.0, end_s=5.0),
        ctx,
    )
    assert res.ok is True
