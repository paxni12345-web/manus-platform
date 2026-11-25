"""Unit tests for VoiceActivityDetector."""

from __future__ import annotations

import math

from packages.realtime.audio.frames import AudioFrame, samples_to_pcm16
from packages.realtime.audio.vad import VadConfig, VoiceActivityDetector


def _thai_speech_like_frame(rate: int = 16000, ms: int = 20) -> AudioFrame:
    n = int(rate * ms / 1000)
    # Modulated formant-like waveform representing voiced Thai syllable.
    samples = [
        int(
            9000 * math.sin(2 * math.pi * 180 * i / rate)
            + 4000 * math.sin(2 * math.pi * 620 * i / rate)
        )
        for i in range(n)
    ]
    return AudioFrame(pcm=samples_to_pcm16(samples), sample_rate=rate)


def _silence_frame(rate: int = 16000, ms: int = 20) -> AudioFrame:
    n = int(rate * ms / 1000)
    return AudioFrame(pcm=b"\x00\x00" * n, sample_rate=rate)


def test_vad_detects_speech_and_ignores_silence() -> None:
    vad = VoiceActivityDetector(VadConfig(sensitivity=0.6, hangover_frames=1))
    silence_res = vad.process(_silence_frame())
    assert silence_res.is_speech is False

    speech_res = vad.process(_thai_speech_like_frame())
    assert speech_res.is_speech is True
    assert speech_res.probability > 0.5
