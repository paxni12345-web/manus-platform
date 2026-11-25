"""Safe FFmpeg argv builder rejecting shell metacharacters and injection."""

from __future__ import annotations

import re

from packages.realtime.video.timeline_spec import TimelineSpec

_FORBIDDEN_CHARS_RE = re.compile(r"[;|&$`><\n\r\x00]")


def _validate_safe_token(value: str, field_name: str) -> str:
    if not value.strip():
        raise ValueError(f"{field_name} must not be empty")
    if _FORBIDDEN_CHARS_RE.search(value):
        raise ValueError(
            f"Unsafe characters detected in {field_name}: command injection rejected"
        )
    if ".." in value.split("/"):
        raise ValueError(f"Path traversal rejected in {field_name}")
    return value


class FfmpegGraphBuilder:
    """Converts a TimelineSpec into a safe FFmpeg argv list (never shell=True)."""

    def build_argv(
        self,
        spec: TimelineSpec,
        output_path: str,
        *,
        ffmpeg_bin: str = "ffmpeg",
    ) -> list[str]:
        """Build an argument list for subprocess.run(..., shell=False)."""
        _validate_safe_token(ffmpeg_bin, "ffmpeg_bin")
        safe_output = _validate_safe_token(output_path, "output_path")

        argv: list[str] = [ffmpeg_bin, "-y"]
        for idx, clip in enumerate(spec.clips):
            safe_src = _validate_safe_token(
                clip.source_path, f"clips[{idx}].source_path"
            )
            start_s = f"{clip.start_ms / 1000.0:.3f}"
            dur_s = f"{(clip.end_ms - clip.start_ms) / 1000.0:.3f}"
            argv.extend(["-ss", start_s, "-t", dur_s, "-i", safe_src])

        for idx, overlay in enumerate(spec.overlays):
            _validate_safe_token(overlay.text, f"overlays[{idx}].text")

        vf_parts = [f"scale={spec.width}:{spec.height}", f"fps={spec.fps}"]
        argv.extend(["-vf", ",".join(vf_parts), safe_output])
        return argv
