"""Unit tests for pure-Python audio resampling."""

from __future__ import annotations

import math

import pytest

from packages.realtime.audio.frames import (
    AudioFrame,
    pcm16_to_samples,
    samples_to_pcm16,
)
from packages.realtime.audio.resample import compute_snr_db, resample_frame


def _sine_samples(
    freq: float, rate: int, duration_s: float, amp: int = 16000
) -> list[int]:
    n = int(rate * duration_s)
    return [int(amp * math.sin(2 * math.pi * freq * i / rate)) for i in range(n)]


@pytest.mark.parametrize(
    ("src", "dst"), [(16000, 48000), (48000, 16000), (24000, 8000)]
)
def test_resample_snr_quality(src: int, dst: int) -> None:
    src_samples = _sine_samples(440.0, src, 0.2)
    frame = AudioFrame(pcm=samples_to_pcm16(src_samples), sample_rate=src)
    out = resample_frame(frame, dst)
    assert out.sample_rate == dst

    got = pcm16_to_samples(out.pcm)
    expected = _sine_samples(440.0, dst, 0.2)
    # Trim edges to avoid boundary transient in Lanczos window.
    snr = compute_snr_db(expected[30:-30], got[30:-30])
    assert snr > 28.0
