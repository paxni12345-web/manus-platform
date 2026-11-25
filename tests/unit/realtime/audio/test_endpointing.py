"""Unit tests for language-aware endpointing."""

from __future__ import annotations

import math

from packages.realtime.audio.endpointing import EndpointConfig, EndpointDetector
from packages.realtime.audio.frames import AudioFrame, samples_to_pcm16
from packages.realtime.audio.vad import VadConfig, VoiceActivityDetector


def _speech_frame(ms: int = 100) -> AudioFrame:
    n = int(16000 * ms / 1000)
    samples = [int(9000 * math.sin(2 * math.pi * 220 * i / 16000)) for i in range(n)]
    return AudioFrame(pcm=samples_to_pcm16(samples), sample_rate=16000)


def _silence_frame(ms: int = 100) -> AudioFrame:
    return AudioFrame(pcm=b"\x00\x00" * int(16000 * ms / 1000), sample_rate=16000)


def test_thai_mid_sentence_pause_not_cut_off() -> None:
    detector = EndpointDetector(
        config=EndpointConfig(
            lang="th", thai_pause_tolerance_ms=900, min_speech_ms=100
        ),
        vad=VoiceActivityDetector(VadConfig(hangover_frames=0)),
    )
    # 200ms speech
    assert detector.update(_speech_frame(200), "วันนี้ผมอยากจะ").should_end is False
    # 500ms pause with Thai continuation word -> should NOT end
    for _ in range(5):
        dec = detector.update(_silence_frame(100), "วันนี้ผมอยากจะไปและ")
        assert dec.should_end is False

    # After final particle + sufficient silence -> should end
    for _ in range(7):
        dec = detector.update(_silence_frame(100), "วันนี้ผมอยากจะไปครับ")
    assert dec.should_end is True
