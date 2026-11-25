"""Multimodal video understanding combining sampled frames and transcript segments."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from packages.contracts.realtime import TranscriptSegment
from packages.realtime.video.frame_sampler import FrameSampler, VideoFrame


@dataclass(frozen=True, slots=True)
class VideoMoment:
    """Time-cited video moment matching a query or summary."""

    start_ms: int
    end_ms: int
    citation: str
    summary: str


@dataclass(frozen=True, slots=True)
class VideoUnderstandingResult:
    """Answer grounded in explicit video timestamp citations."""

    answer: str
    moments: list[VideoMoment]


def _fmt_ts(ms: int) -> str:
    total_s = max(0, ms // 1000)
    minutes, secs = divmod(total_s, 60)
    return f"{minutes:02d}:{secs:02d}"


class VideoUnderstandingService:
    """Answers questions over video frames + transcripts with timestamp citations."""

    def __init__(self, sampler: FrameSampler | None = None) -> None:
        self.sampler = sampler or FrameSampler(max_frames=16)

    def analyze(
        self,
        *,
        query: str,
        frames: Sequence[VideoFrame],
        transcript: Sequence[TranscriptSegment],
    ) -> VideoUnderstandingResult:
        """Produce a grounded answer citing relevant time ranges."""
        sampled = self.sampler.sample(frames)
        query_tokens = {tok.lower() for tok in query.split() if tok.strip()}
        moments: list[VideoMoment] = []

        for seg in transcript:
            seg_lower = seg.text.lower()
            if not query_tokens or any(tok in seg_lower for tok in query_tokens):
                cite = f"[{_fmt_ts(seg.start_ms)} - {_fmt_ts(seg.end_ms)}]"
                moments.append(
                    VideoMoment(
                        start_ms=seg.start_ms,
                        end_ms=seg.end_ms,
                        citation=cite,
                        summary=seg.text,
                    )
                )

        if not moments and sampled:
            cite = f"[{_fmt_ts(sampled[0].ts_ms)} - {_fmt_ts(sampled[-1].ts_ms)}]"
            moments.append(
                VideoMoment(
                    start_ms=sampled[0].ts_ms,
                    end_ms=sampled[-1].ts_ms,
                    citation=cite,
                    summary=f"Analyzed {len(sampled)} key frames",
                )
            )

        if not moments:
            return VideoUnderstandingResult(
                answer="No matching video moments found.", moments=[]
            )

        answer_parts = [f"{m.citation} {m.summary}" for m in moments]
        return VideoUnderstandingResult(answer="; ".join(answer_parts), moments=moments)
