"""Unit tests for FrameSampler budget enforcement."""

from __future__ import annotations

from packages.realtime.video.frame_sampler import FrameSampler, VideoFrame


def test_frame_sampler_respects_budget() -> None:
    frames = [
        VideoFrame(frame_idx=i, ts_ms=i * 100, signature=(float(i % 5), float(i)))
        for i in range(50)
    ]
    sampler = FrameSampler(max_frames=8)
    selected = sampler.sample(frames)
    assert len(selected) <= 8
    assert selected[0].frame_idx == 0
    assert selected[-1].frame_idx == 49
