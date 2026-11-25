"""Lightweight, tunable Voice Activity Detection (VAD) in pure Python."""

from __future__ import annotations

import math
from dataclasses import dataclass

from packages.realtime.audio.frames import AudioFrame, mix_to_mono, pcm16_to_samples


@dataclass(slots=True)
class VadConfig:
    """Configuration for VoiceActivityDetector."""

    sensitivity: float = 0.5
    sample_rate: int = 16000
    frame_ms: int = 20
    hangover_frames: int = 3

    def __post_init__(self) -> None:
        if not 0.0 <= self.sensitivity <= 1.0:
            raise ValueError(
                f"sensitivity must be in [0.0, 1.0], got {self.sensitivity}"
            )
        if self.hangover_frames < 0:
            raise ValueError("hangover_frames must be non-negative")


@dataclass(frozen=True, slots=True)
class VadDecision:
    """Result of evaluating a single AudioFrame for speech activity."""

    is_speech: bool
    probability: float
    rms_db: float
    zcr: float


class VoiceActivityDetector:
    """Energy + zero-crossing rate VAD with adaptive noise floor and hangover."""

    def __init__(self, config: VadConfig | None = None) -> None:
        self.config = config or VadConfig()
        self._noise_floor_rms: float = 0.002
        self._hangover_remaining: int = 0

    def reset(self) -> None:
        """Reset adaptive noise floor and hangover state."""
        self._noise_floor_rms = 0.002
        self._hangover_remaining = 0

    def process(self, frame: AudioFrame) -> VadDecision:
        """Evaluate an AudioFrame and return a VadDecision."""
        mono = mix_to_mono(frame)
        samples = pcm16_to_samples(mono.pcm)
        if not samples:
            return VadDecision(is_speech=False, probability=0.0, rms_db=-100.0, zcr=0.0)

        norm = [s / 32768.0 for s in samples]
        rms = math.sqrt(sum(x * x for x in norm) / len(norm))
        rms_db = 20.0 * math.log10(max(rms, 1e-6))

        crossings = sum(
            1
            for i in range(1, len(norm))
            if (norm[i - 1] >= 0.0 > norm[i]) or (norm[i - 1] < 0.0 <= norm[i])
        )
        zcr = crossings / max(1, len(norm) - 1)

        # Higher sensitivity -> lower threshold above noise floor.
        snr_factor = 4.5 - (3.0 * self.config.sensitivity)
        energy_threshold = max(
            0.008 * (1.2 - 0.6 * self.config.sensitivity),
            self._noise_floor_rms * snr_factor,
        )

        # Speech typically has ZCR in [0.01, 0.45] (pure DC/hum < 0.005, hiss > 0.55).
        zcr_speech_like = 0.008 <= zcr <= 0.50
        raw_speech = rms > energy_threshold and zcr_speech_like

        if not raw_speech and rms < energy_threshold * 0.9:
            self._noise_floor_rms = 0.95 * self._noise_floor_rms + 0.05 * max(
                rms, 0.0005
            )

        if raw_speech:
            self._hangover_remaining = self.config.hangover_frames
            is_speech = True
        elif self._hangover_remaining > 0:
            self._hangover_remaining -= 1
            is_speech = True
        else:
            is_speech = False

        ratio = rms / max(energy_threshold, 1e-6)
        prob = min(1.0, max(0.0, (ratio - 0.5) / 1.5)) if zcr_speech_like else 0.0
        return VadDecision(
            is_speech=is_speech,
            probability=round(prob, 4),
            rms_db=round(rms_db, 2),
            zcr=round(zcr, 4),
        )
