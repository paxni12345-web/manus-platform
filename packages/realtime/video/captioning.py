"""Bilingual Thai/English video subtitle captioning aligned to audio timestamps."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from packages.contracts.realtime import TranscriptSegment


@dataclass(frozen=True, slots=True)
class SubtitleCue:
    """Timed subtitle cue for SRT/WebVTT export."""

    index: int
    start_ms: int
    end_ms: int
    text: str


def _format_srt_ts(ms: int) -> str:
    ms = max(0, ms)
    hours, rem = divmod(ms, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    seconds, millis = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{millis:03d}"


class CaptionGenerator:
    """Generates time-aligned Thai/English subtitle cues and SRT output."""

    def __init__(self, max_chars_per_cue: int = 80, min_cue_ms: int = 400) -> None:
        self.max_chars_per_cue = max_chars_per_cue
        self.min_cue_ms = min_cue_ms

    def generate_cues(self, segments: Sequence[TranscriptSegment]) -> list[SubtitleCue]:
        """Convert TranscriptSegments into ordered SubtitleCues aligned to audio."""
        cues: list[SubtitleCue] = []
        ordered = sorted(segments, key=lambda s: (s.start_ms, s.end_ms))
        idx = 1
        for seg in ordered:
            text = seg.text.strip()
            if not text:
                continue
            start = seg.start_ms
            end = max(seg.end_ms, start + self.min_cue_ms)
            cues.append(SubtitleCue(index=idx, start_ms=start, end_ms=end, text=text))
            idx += 1
        return cues

    def to_srt(self, cues: Sequence[SubtitleCue]) -> str:
        """Render SubtitleCues in standard SubRip (.srt) format."""
        blocks: list[str] = []
        for cue in cues:
            blocks.append(
                f"{cue.index}\n"
                f"{_format_srt_ts(cue.start_ms)} --> {_format_srt_ts(cue.end_ms)}\n"
                f"{cue.text}"
            )
        return "\n\n".join(blocks)
