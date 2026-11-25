"""Unit tests for CaptionGenerator timestamp alignment."""

from __future__ import annotations

from packages.contracts.realtime import TranscriptSegment
from packages.realtime.video.captioning import CaptionGenerator


def test_caption_timing_within_300ms_of_audio() -> None:
    segs = [
        TranscriptSegment(
            session_id="v-1",
            speaker="user",
            start_ms=1200,
            end_ms=3400,
            text="สวัสดีครับ ยินดีต้อนรับ",
        )
    ]
    gen = CaptionGenerator()
    cues = gen.generate_cues(segs)
    assert len(cues) == 1
    assert abs(cues[0].start_ms - 1200) <= 300
    assert abs(cues[0].end_ms - 3400) <= 300
    srt = gen.to_srt(cues)
    assert "00:00:01,200 --> 00:00:03,400" in srt
