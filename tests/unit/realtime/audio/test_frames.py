"""Unit tests for audio frames helpers."""

from __future__ import annotations

import math

import pytest

from packages.realtime.audio.frames import (
    AudioFrame,
    chunk_frame,
    concat_frames,
    frame_duration_ms,
    mix_to_mono,
    pcm16_to_samples,
    rms_energy,
    samples_to_pcm16,
    slice_frame,
)


def _sine_pcm(freq: float, rate: int, duration_ms: int, amp: int = 12000) -> bytes:
    n = int(rate * duration_ms / 1000)
    samples = [int(amp * math.sin(2 * math.pi * freq * i / rate)) for i in range(n)]
    return samples_to_pcm16(samples)


def test_frame_duration_and_slice_concat() -> None:
    pcm = _sine_pcm(440.0, 16000, 100)
    frame = AudioFrame(pcm=pcm, sample_rate=16000, channels=1, ts_ms=10)
    assert frame_duration_ms(frame) == pytest.approx(100.0)

    chunks = chunk_frame(frame, 20)
    assert len(chunks) == 5
    assert chunks[0].ts_ms == 10
    assert chunks[1].ts_ms == 30

    rejoined = concat_frames(chunks)
    assert rejoined.pcm == frame.pcm
    assert rejoined.sample_rate == 16000

    sub = slice_frame(frame, 20, 60)
    assert sub.duration_ms == pytest.approx(40.0)
    assert sub.ts_ms == 30


def test_mix_to_mono_and_rms() -> None:
    stereo_samples = [1000, -1000, 4000, 2000]
    frame = AudioFrame(
        pcm=samples_to_pcm16(stereo_samples), sample_rate=16000, channels=2
    )
    mono = mix_to_mono(frame)
    assert mono.channels == 1
    assert pcm16_to_samples(mono.pcm) == [0, 3000]
    assert rms_energy(mono) > 0.0
