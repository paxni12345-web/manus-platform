"""Unit tests for packages/sandbox/toolserver/services/screen_recorder.py."""

from __future__ import annotations

from pathlib import Path

from packages.sandbox.toolserver.services.screen_recorder import (
    ScreenRecorder,
    ScreenRecorderConfig,
)


def test_screen_recorder_builds_bounded_command_and_dry_run(tmp_path: Path) -> None:
    """Builds ffmpeg command with -preset veryfast and duration/size bounds."""
    sr = ScreenRecorder(
        output_dir=tmp_path,
        config=ScreenRecorderConfig(max_duration_s=120, max_size_bytes=5_000_000),
    )
    cmd = sr.build_command(tmp_path / "out.mp4")
    assert "veryfast" in cmd
    assert "120" in cmd
    assert "5000000" in cmd

    out = sr.start("demo", dry_run=True)
    assert out.is_file()
    assert sr.stop() == out
