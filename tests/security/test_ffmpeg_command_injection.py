"""Security test: FFmpeg argv builder rejects shell metacharacters and traversal."""

from __future__ import annotations

import pytest

from packages.realtime.video.ffmpeg_graph import FfmpegGraphBuilder
from packages.realtime.video.timeline_spec import (
    TimelineClip,
    TimelineOverlay,
    TimelineSpec,
)


@pytest.mark.security
@pytest.mark.parametrize(
    "malicious_path",
    [
        "clip.mp4; rm -rf /",
        "clip.mp4 | cat /etc/passwd",
        "clip.mp4 && id",
        "$(whoami).mp4",
        "`id`.mp4",
        "../../etc/passwd",
        "clip.mp4\nrm -rf /",
    ],
)
def test_ffmpeg_graph_builder_rejects_injection_in_source_path(
    malicious_path: str,
) -> None:
    """Shell metacharacters and path traversal in clip paths are rejected."""
    spec = TimelineSpec(
        clips=[TimelineClip(source_path=malicious_path, start_ms=0, end_ms=1000)]
    )
    builder = FfmpegGraphBuilder()
    with pytest.raises(ValueError):
        builder.build_argv(spec, "/tmp/out.mp4")


@pytest.mark.security
def test_ffmpeg_graph_builder_rejects_injection_in_overlay_and_output() -> None:
    """Shell metacharacters in overlay text or output path are rejected."""
    builder = FfmpegGraphBuilder()
    bad_overlay = TimelineSpec(
        clips=[TimelineClip(source_path="/tmp/in.mp4", start_ms=0, end_ms=1000)],
        overlays=[TimelineOverlay(text="hello; id", start_ms=0, end_ms=500)],
    )
    with pytest.raises(ValueError, match="command injection"):
        builder.build_argv(bad_overlay, "/tmp/out.mp4")

    clean_spec = TimelineSpec(
        clips=[TimelineClip(source_path="/tmp/in.mp4", start_ms=0, end_ms=1000)]
    )
    with pytest.raises(ValueError, match="command injection"):
        builder.build_argv(clean_spec, "/tmp/out.mp4; echo pwned")
