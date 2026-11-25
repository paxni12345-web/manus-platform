"""Unit tests for noise suppression."""

from __future__ import annotations

import math

from packages.realtime.audio.frames import (
    AudioFrame,
    pcm16_to_samples,
    samples_to_pcm16,
)
from packages.realtime.audio.noise import (
    NoiseSuppressorConfig,
    SpectralGateNoiseSuppressor,
)
from packages.realtime.audio.resample import compute_snr_db


def test_noise_suppressor_improves_snr_and_can_disable() -> None:
    n = 320
    clean = [int(12000 * math.sin(2 * math.pi * 440 * i / 16000)) for i in range(n)]
    noise_only = [int(180 * math.sin(2 * math.pi * 3100 * i / 16000)) for i in range(n)]
    noisy_speech = [c + nz for c, nz in zip(clean, noise_only, strict=True)]

    suppressor = SpectralGateNoiseSuppressor(
        NoiseSuppressorConfig(enabled=True, strength=0.9, initial_noise_rms=0.01)
    )
    # Prime with quiet noise frame.
    suppressor.process(AudioFrame(pcm=samples_to_pcm16(noise_only), sample_rate=16000))
    # Suppress noise on quiet frame.
    quiet_out = suppressor.process(
        AudioFrame(pcm=samples_to_pcm16(noise_only), sample_rate=16000)
    )
    assert max(abs(s) for s in pcm16_to_samples(quiet_out.pcm)) < max(
        abs(s) for s in noise_only
    )

    speech_out = suppressor.process(
        AudioFrame(pcm=samples_to_pcm16(noisy_speech), sample_rate=16000)
    )
    assert compute_snr_db(clean, pcm16_to_samples(speech_out.pcm)) > 25.0

    # Disabled mode is exact pass-through.
    disabled = SpectralGateNoiseSuppressor(NoiseSuppressorConfig(enabled=False))
    raw = AudioFrame(pcm=samples_to_pcm16(noisy_speech), sample_rate=16000)
    assert disabled.process(raw) == raw
