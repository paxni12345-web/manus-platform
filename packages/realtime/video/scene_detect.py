"""Video scene boundary detection from frame feature signatures."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from packages.realtime.video.frame_sampler import VideoFrame


@dataclass(frozen=True, slots=True)
class SceneCut:
    """Detected scene segment with start/end timestamps and change score."""

    start_ms: int
    end_ms: int
    score: float


class SceneDetector:
    """Detects scene transitions when consecutive frame delta exceeds threshold."""

    def __init__(self, threshold: float = 0.5) -> None:
        if threshold <= 0.0:
            raise ValueError("threshold must be positive")
        self.threshold = threshold

    def detect(self, frames: Sequence[VideoFrame]) -> list[SceneCut]:
        """Partition frames into SceneCut segments."""
        if not frames:
            return []
        cuts: list[SceneCut] = []
        scene_start = frames[0].ts_ms
        max_score = 0.0

        for idx in range(1, len(frames)):
            prev_sig = frames[idx - 1].signature
            curr_sig = frames[idx].signature
            if prev_sig and curr_sig and len(prev_sig) == len(curr_sig):
                diff = sum(
                    abs(a - b) for a, b in zip(prev_sig, curr_sig, strict=True)
                ) / max(1, len(curr_sig))
            else:
                diff = 0.0
            max_score = max(max_score, diff)
            if diff >= self.threshold:
                cuts.append(
                    SceneCut(
                        start_ms=scene_start,
                        end_ms=frames[idx - 1].ts_ms,
                        score=round(diff, 4),
                    )
                )
                scene_start = frames[idx].ts_ms
                max_score = 0.0

        cuts.append(
            SceneCut(
                start_ms=scene_start,
                end_ms=frames[-1].ts_ms,
                score=round(max_score, 4),
            )
        )
        return cuts
