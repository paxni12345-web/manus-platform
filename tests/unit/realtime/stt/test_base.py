"""Contract tests verifying all STT providers satisfy SttProvider protocol."""

from __future__ import annotations

import math
from collections.abc import AsyncIterator

import pytest

from packages.realtime.audio.frames import AudioFrame, samples_to_pcm16
from packages.realtime.stt.azure_stt import AzureSttProvider
from packages.realtime.stt.base import SttConfig, SttEvent, SttProvider
from packages.realtime.stt.deepgram_stream import DeepgramSttProvider
from packages.realtime.stt.google_stt import GoogleSttProvider
from packages.realtime.stt.whisper_local import WhisperLocalSttProvider


async def _sample_frames() -> AsyncIterator[AudioFrame]:
    samples = [int(8000 * math.sin(2 * math.pi * 300 * i / 16000)) for i in range(1600)]
    yield AudioFrame(pcm=samples_to_pcm16(samples), sample_rate=16000, ts_ms=0)


@pytest.mark.parametrize(
    "provider",
    [
        DeepgramSttProvider(),
        WhisperLocalSttProvider(),
        GoogleSttProvider(),
        AzureSttProvider(),
    ],
)
async def test_all_stt_providers_share_contract(provider: SttProvider) -> None:
    assert isinstance(provider, SttProvider)
    assert provider.supports_lang("th") is True
    assert provider.supports_lang("en") is True

    events: list[SttEvent] = [
        ev async for ev in provider.stream(_sample_frames(), SttConfig(lang="th"))
    ]
    assert len(events) >= 1
    assert any(ev.is_final for ev in events)
    for ev in events:
        assert 0.0 <= ev.confidence <= 1.0
        assert ev.provider == provider.name
