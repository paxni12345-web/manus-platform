"""Base TTS streaming contract and deterministic frame synthesis helper."""

from __future__ import annotations

import math
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from packages.realtime.audio.frames import AudioFrame, samples_to_pcm16


@dataclass(frozen=True, slots=True)
class TtsConfig:
    """Configuration for TTS synthesis."""

    voice: str = "th-TH-Standard-A"
    style: str = "neutral"
    lang: str = "th"
    sample_rate: int = 16000
    speed: float = 1.0


@runtime_checkable
class TtsProvider(Protocol):
    """Protocol implemented by all streaming TTS providers."""

    name: str

    def supports_lang(self, lang: str) -> bool:
        """Return True if this provider supports the requested language."""
        ...

    def synth_stream(
        self,
        text: str,
        voice: str | None = None,
        style: str = "neutral",
        config: TtsConfig | None = None,
    ) -> AsyncIterator[AudioFrame]:
        """Synthesize text into a stream of AudioFrame chunks."""
        ...


def synthesize_tone_frames(
    text: str, sample_rate: int = 16000, frame_ms: int = 20
) -> list[AudioFrame]:
    """Generate deterministic PCM16 frames proportional to text length."""
    if not text.strip():
        return []
    num_frames = max(1, min(10, len(text.strip()) // 4 + 1))
    samples_per_frame = int(sample_rate * frame_ms / 1000)
    frames: list[AudioFrame] = []
    for idx in range(num_frames):
        samples = [
            int(
                4000
                * math.sin(
                    2 * math.pi * 320 * (idx * samples_per_frame + i) / sample_rate
                )
            )
            for i in range(samples_per_frame)
        ]
        frames.append(
            AudioFrame(
                pcm=samples_to_pcm16(samples),
                sample_rate=sample_rate,
                channels=1,
                ts_ms=idx * frame_ms,
            )
        )
    return frames
