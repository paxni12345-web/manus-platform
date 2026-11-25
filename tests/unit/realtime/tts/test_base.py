"""Contract tests verifying all TTS providers share TtsProvider interface."""

from __future__ import annotations

import pytest

from packages.realtime.audio.frames import AudioFrame
from packages.realtime.tts.azure_tts import AzureTtsProvider
from packages.realtime.tts.base import TtsConfig, TtsProvider
from packages.realtime.tts.elevenlabs import ElevenLabsTtsProvider
from packages.realtime.tts.google_tts import GoogleTtsProvider
from packages.realtime.tts.local_thai_tts import LocalThaiTtsProvider
from packages.realtime.tts.openai_compat_tts import OpenAiCompatTtsProvider


@pytest.mark.parametrize(
    "provider",
    [
        ElevenLabsTtsProvider(),
        GoogleTtsProvider(),
        AzureTtsProvider(),
        OpenAiCompatTtsProvider(),
        LocalThaiTtsProvider(),
    ],
)
async def test_all_tts_providers_share_contract(provider: TtsProvider) -> None:
    assert isinstance(provider, TtsProvider)
    assert provider.supports_lang("th") is True

    frames: list[AudioFrame] = [
        frame
        async for frame in provider.synth_stream(
            "สวัสดีครับ", config=TtsConfig(lang="th", sample_rate=16000)
        )
    ]
    assert len(frames) >= 1
    assert all(f.sample_rate == 16000 for f in frames)
