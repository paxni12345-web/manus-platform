"""Unit tests for WhisperLocalSttProvider chunked Thai transcription."""

from __future__ import annotations

import math
from collections.abc import AsyncIterator

from packages.realtime.audio.frames import AudioFrame, samples_to_pcm16
from packages.realtime.stt.base import SttConfig
from packages.realtime.stt.whisper_local import WhisperConfig, WhisperLocalSttProvider


async def _thai_audio_chunks() -> AsyncIterator[AudioFrame]:
    samples = [int(9000 * math.sin(2 * math.pi * 240 * i / 16000)) for i in range(8000)]
    yield AudioFrame(pcm=samples_to_pcm16(samples), sample_rate=16000, ts_ms=0)
    yield AudioFrame(pcm=samples_to_pcm16(samples), sample_rate=16000, ts_ms=500)


async def test_whisper_local_thai_chunks() -> None:
    provider = WhisperLocalSttProvider(
        whisper_config=WhisperConfig(chunk_ms=500),
        decode_fn=lambda chunk, cfg: "สรุปรายงานประจำวัน",
    )
    events = [
        ev async for ev in provider.stream(_thai_audio_chunks(), SttConfig(lang="th"))
    ]
    assert len(events) == 2
    assert events[-1].is_final is True
    assert "สรุปรายงานประจำวัน" in events[-1].text
