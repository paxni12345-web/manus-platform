"""Unit tests for VideoUnderstandingService timestamp citations."""

from __future__ import annotations

from packages.contracts.realtime import TranscriptSegment
from packages.realtime.video.frame_sampler import VideoFrame
from packages.realtime.video.understanding import VideoUnderstandingService


def test_video_understanding_cites_time_ranges() -> None:
    frames = [VideoFrame(frame_idx=0, ts_ms=0), VideoFrame(frame_idx=1, ts_ms=10_000)]
    transcript = [
        TranscriptSegment(
            session_id="v-1",
            speaker="presenter",
            start_ms=5000,
            end_ms=12000,
            text="สรุปยอดขายไตรมาส 4 เติบโต 20%",
        )
    ]
    res = VideoUnderstandingService().analyze(
        query="ยอดขาย", frames=frames, transcript=transcript
    )
    assert len(res.moments) == 1
    assert "[00:05 - 00:12]" in res.answer
