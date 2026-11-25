"""Pure-Python audio resampling across 8k/16k/24k/48k sample rates."""

from __future__ import annotations

import math
from collections.abc import Sequence

from packages.realtime.audio.frames import (
    AudioFrame,
    pcm16_to_samples,
    samples_to_pcm16,
)

SUPPORTED_SAMPLE_RATES: tuple[int, ...] = (8000, 16000, 24000, 48000)


def _sinc(x: float) -> float:
    if abs(x) < 1e-12:
        return 1.0
    px = math.pi * x
    return math.sin(px) / px


def _lanczos_kernel(x: float, a: int = 3) -> float:
    if abs(x) >= a:
        return 0.0
    return _sinc(x) * _sinc(x / a)


def _resample_channel(
    samples: Sequence[int], src_rate: int, dst_rate: int, a: int = 3
) -> list[int]:
    if src_rate == dst_rate or not samples:
        return list(samples)
    n_in = len(samples)
    n_out = max(1, round(n_in * dst_rate / src_rate))
    ratio = src_rate / dst_rate
    # Low-pass cutoff when downsampling to prevent aliasing.
    cutoff = min(1.0, dst_rate / src_rate)
    out: list[int] = []
    for i in range(n_out):
        center = i * ratio
        left = max(0, int(math.floor(center - a / cutoff)))
        right = min(n_in - 1, int(math.ceil(center + a / cutoff)))
        acc = 0.0
        weight_sum = 0.0
        for j in range(left, right + 1):
            w = _lanczos_kernel((center - j) * cutoff, a=a)
            acc += samples[j] * w
            weight_sum += w
        val = acc / weight_sum if abs(weight_sum) > 1e-12 else 0.0
        out.append(max(-32768, min(32767, round(val))))
    return out


def resample_pcm16(
    pcm: bytes, src_rate: int, dst_rate: int, channels: int = 1
) -> bytes:
    """Resample 16-bit signed PCM bytes between supported sample rates."""
    if src_rate not in SUPPORTED_SAMPLE_RATES:
        raise ValueError(f"Unsupported src_rate {src_rate}")
    if dst_rate not in SUPPORTED_SAMPLE_RATES:
        raise ValueError(f"Unsupported dst_rate {dst_rate}")
    if channels not in (1, 2):
        raise ValueError(f"channels must be 1 or 2, got {channels}")
    if src_rate == dst_rate or not pcm:
        return pcm
    interleaved = pcm16_to_samples(pcm)
    if channels == 1:
        return samples_to_pcm16(_resample_channel(interleaved, src_rate, dst_rate))
    left = interleaved[0::2]
    right = interleaved[1::2]
    r_left = _resample_channel(left, src_rate, dst_rate)
    r_right = _resample_channel(right, src_rate, dst_rate)
    merged: list[int] = []
    for l_val, r_val in zip(r_left, r_right, strict=True):
        merged.append(l_val)
        merged.append(r_val)
    return samples_to_pcm16(merged)


def resample_frame(frame: AudioFrame, target_rate: int) -> AudioFrame:
    """Resample an AudioFrame to target_rate (8k/16k/24k/48k)."""
    resampled = resample_pcm16(
        frame.pcm, frame.sample_rate, target_rate, channels=frame.channels
    )
    return AudioFrame(
        pcm=resampled,
        sample_rate=target_rate,
        channels=frame.channels,
        ts_ms=frame.ts_ms,
    )


def compute_snr_db(reference: Sequence[float], test: Sequence[float]) -> float:
    """Compute Signal-to-Noise Ratio in dB between reference and test signals."""
    length = min(len(reference), len(test))
    if length == 0:
        return 0.0
    sig_power = sum(reference[i] ** 2 for i in range(length))
    noise_power = sum((reference[i] - test[i]) ** 2 for i in range(length))
    if noise_power <= 1e-12:
        return 100.0
    if sig_power <= 1e-12:
        return -100.0
    return 10.0 * math.log10(sig_power / noise_power)
