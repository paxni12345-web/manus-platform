"""Scene-aware video frame sampling respecting a strict frame budget."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class VideoFrame:
    """Lightweight video frame metadata and feature signature."""

    frame_idx: int
    ts_ms: int
    signature: tuple[float, ...] = ()


class FrameSampler:
    """Selects representative key frames without exceeding max_frames budget."""

    def __init__(self, max_frames: int = 16) -> None:
        if max_frames <= 0:
            raise ValueError("max_frames must be positive")
        self.max_frames = max_frames

    def sample(self, frames: Sequence[VideoFrame]) -> list[VideoFrame]:
        """Return at most max_frames key frames prioritized by visual change."""
        if not frames:
            return []
        if len(frames) <= self.max_frames:
            return list(frames)

        # Always include first and last frame, then pick highest-delta frames.
        if self.max_frames == 1:
            return [frames[0]]
        if self.max_frames == 2:
            return [frames[0], frames[-1]]

        scored: list[tuple[float, int]] = []
        for idx in range(1, len(frames) - 1):
            prev_sig = frames[idx - 1].signature
            curr_sig = frames[idx].signature
            if prev_sig and curr_sig and len(prev_sig) == len(curr_sig):
                diff = sum(abs(a - b) for a, b in zip(prev_sig, curr_sig, strict=True))
            else:
                diff = 1.0
            scored.append((diff, idx))

        scored.sort(key=lambda item: (-item[0], item[1]))
        chosen_indices = sorted(
            [0] + [idx for _, idx in scored[: self.max_frames - 2]] + [len(frames) - 1]
        )
        return [frames[i] for i in chosen_indices]
