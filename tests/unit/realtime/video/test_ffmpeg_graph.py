"""Unit tests for FfmpegGraphBuilder shell injection rejection."""

from __future__ import annotations

import pytest

from packages.realtime.video.ffmpeg_graph import FfmpegGraphBuilder
from packages.realtime.video.timeline_spec import (
    TimelineClip,
    TimelineOverlay,
    TimelineSpec,
)


def test_ffmpeg_graph_rejects_shell_metacharacters() -> None:
    builder = FfmpegGraphBuilder()
    bad_spec = TimelineSpec(
        clips=[TimelineClip(source_path="in.mp4; rm -rf /", start_ms=0, end_ms=1000)]
    )
    with pytest.raises(ValueError, match="command injection"):
        builder.build_argv(bad_spec, "out.mp4")

    bad_overlay = TimelineSpec(
        clips=[TimelineClip(source_path="in.mp4", start_ms=0, end_ms=1000)],
        overlays=[TimelineOverlay(text="$(whoami)", start_ms=0, end_ms=500)],
    )
    with pytest.raises(ValueError, match="command injection"):
        builder.build_argv(bad_overlay, "out.mp4")

    good_spec = TimelineSpec(
        clips=[TimelineClip(source_path="in.mp4", start_ms=0, end_ms=1000)]
    )
    argv = builder.build_argv(good_spec, "out.mp4")
    assert argv[0] == "ffmpeg"
    assert argv[-1] == "out.mp4"
