"""Noise suppression interface and pure-Python spectral-gate implementation."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Protocol

from packages.realtime.audio.frames import (
    AudioFrame,
    pcm16_to_samples,
    samples_to_pcm16,
)


class NoiseSuppressorProtocol(Protocol):
    """Protocol for external or built-in noise suppression adapters."""

    def process(self, frame: AudioFrame) -> AudioFrame:
        """Return a noise-reduced AudioFrame."""
        ...

    def reset(self) -> None:
        """Reset internal noise estimation state."""
        ...


@dataclass(slots=True)
class NoiseSuppressorConfig:
    """Configuration for SpectralGateNoiseSuppressor."""

    enabled: bool = True
    strength: float = 0.75
    noise_floor_alpha: float = 0.92
    initial_noise_rms: float = 0.01

    def __post_init__(self) -> None:
        if not 0.0 <= self.strength <= 1.0:
            raise ValueError(f"strength must be in [0.0, 1.0], got {self.strength}")


class SpectralGateNoiseSuppressor:
    """Pure-Python adaptive noise gate / soft-knee denoiser."""

    def __init__(self, config: NoiseSuppressorConfig | None = None) -> None:
        self.config = config or NoiseSuppressorConfig()
        self._noise_rms = self.config.initial_noise_rms

    def reset(self) -> None:
        """Reset adaptive noise floor estimate."""
        self._noise_rms = self.config.initial_noise_rms

    def process(self, frame: AudioFrame) -> AudioFrame:
        """Suppress stationary background noise unless disabled."""
        if not self.config.enabled or not frame.pcm:
            return frame

        samples = pcm16_to_samples(frame.pcm)
        norm = [s / 32768.0 for s in samples]
        frame_rms = math.sqrt(sum(x * x for x in norm) / len(norm))

        # Update noise floor estimate only on quiet frames.
        if frame_rms <= self._noise_rms * 1.5:
            alpha = self.config.noise_floor_alpha
            self._noise_rms = alpha * self._noise_rms + (1.0 - alpha) * frame_rms

        gate_threshold = max(self._noise_rms * 1.6, 1e-4)
        attenuation = 1.0 - self.config.strength

        out_samples: list[int] = []
        for x in norm:
            abs_x = abs(x)
            if abs_x < gate_threshold:
                gain = attenuation * (abs_x / gate_threshold)
            else:
                gain = 1.0
            out_samples.append(max(-32768, min(32767, round(x * gain * 32768.0))))

        return AudioFrame(
            pcm=samples_to_pcm16(out_samples),
            sample_rate=frame.sample_rate,
            channels=frame.channels,
            ts_ms=frame.ts_ms,
        )
