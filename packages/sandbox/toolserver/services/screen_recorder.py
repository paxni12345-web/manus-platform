"""Bounded MP4 screen recorder (`ffmpeg -preset veryfast`) for session replay.

Callers: recordings router, toolserver lifecycle, and unit tests.
Constraints: Enforces max duration & max file size; never imports DB/secrets; <130 LOC.
"""

from __future__ import annotations

import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class ScreenRecorderConfig:
    """Bounded screen recording parameters."""

    display: str = ":99"
    fps: int = 12
    max_duration_s: int = 600
    max_size_bytes: int = 100 * 1024 * 1024


@dataclass
class ScreenRecorder:
    """Manages bounded ffmpeg X11 screen recording to MP4."""

    output_dir: Path
    config: ScreenRecorderConfig = field(default_factory=ScreenRecorderConfig)
    _which: Callable[[str], str | None] = shutil.which
    _proc: subprocess.Popen[bytes] | None = None
    _current_file: Path | None = None

    @property
    def is_recording(self) -> bool:
        """Return True if a recording process is currently active."""
        return self._proc is not None and self._proc.poll() is None

    def build_command(self, out_path: Path) -> list[str]:
        """Build bounded ffmpeg command with `-preset veryfast` and duration cap."""
        return [
            self._which("ffmpeg") or "ffmpeg",
            "-y",
            "-f",
            "x11grab",
            "-framerate",
            str(self.config.fps),
            "-i",
            self.config.display,
            "-t",
            str(self.config.max_duration_s),
            "-fs",
            str(self.config.max_size_bytes),
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-pix_fmt",
            "yuv420p",
            str(out_path),
        ]

    def start(self, recording_id: str = "session", *, dry_run: bool = False) -> Path:
        """Start recording to `<output_dir>/<recording_id>.mp4`."""
        self.output_dir.mkdir(parents=True, exist_ok=True)
        out = self.output_dir / f"{Path(recording_id).name}.mp4"
        self._current_file = out
        if dry_run:
            out.write_bytes(b"\x00\x00\x00\x18ftypmp42")
            return out
        if not self._which("ffmpeg"):
            raise RuntimeError("ffmpeg binary not found")
        self._proc = subprocess.Popen(  # noqa: S603
            self.build_command(out),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return out

    def stop(self) -> Path | None:
        """Stop recording cleanly and return the output MP4 path."""
        if self._proc is not None and self._proc.poll() is None:
            self._proc.terminate()
        self._proc = None
        return self._current_file
