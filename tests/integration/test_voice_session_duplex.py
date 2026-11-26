"""Integration test: duplex voice session with simulated STT/TTS and barge-in."""

from __future__ import annotations

from collections.abc import AsyncIterator

import pytest

from packages.contracts.realtime import RecordingConsentStatus, VoiceSessionSpec
from packages.realtime.audio.frames import AudioFrame
from packages.realtime.stt.base import SttConfig, SttEvent
from packages.realtime.tts.base import TtsConfig, synthesize_tone_frames
from packages.realtime.voice.session import VoiceSessionService
from packages.realtime.voice.transcript_store import TranscriptStore


class _FakeSttProvider:
    name = "fake-stt"

    def __init__(self, transcript: str) -> None:
        self._transcript = transcript

    def supports_lang(self, lang: str) -> bool:
        return lang in ("th", "en")

    async def stream(
        self,
        frames: AsyncIterator[AudioFrame],
        config: SttConfig | None = None,
    ) -> AsyncIterator[SttEvent]:
        async for _ in frames:
            pass
        lang = config.lang if config else "th"
        yield SttEvent(
            is_final=False,
            text=self._transcript[:4],
            confidence=0.6,
            lang=lang,
            start_ms=0,
            end_ms=100,
            provider=self.name,
        )
        yield SttEvent(
            is_final=True,
            text=self._transcript,
            confidence=0.98,
            lang=lang,
            start_ms=0,
            end_ms=400,
            provider=self.name,
        )


class _FakeTtsProvider:
    name = "fake-tts"

    def supports_lang(self, lang: str) -> bool:
        return lang in ("th", "en")

    async def synth_stream(
        self,
        text: str,
        voice: str | None = None,
        style: str = "neutral",
        config: TtsConfig | None = None,
    ) -> AsyncIterator[AudioFrame]:
        _ = (voice, style, config)
        for frame in synthesize_tone_frames(text):
            yield frame


async def _audio_frames(count: int = 3) -> AsyncIterator[AudioFrame]:
    for idx in range(count):
        yield AudioFrame(pcm=b"\x00\x01" * 320, sample_rate=16000, ts_ms=idx * 20)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_voice_session_duplex_turn_and_barge_in() -> None:
    spec = VoiceSessionSpec(
        session_id="vsess-001",
        task_id="task-voice-1",
        user_id="user-voice-1",
        lang="en",
        consent=RecordingConsentStatus.granted,
        ai_disclosure_acknowledged=True,
    )
    transcript_store = TranscriptStore()

    async def agent_reply(user_text: str, _: VoiceSessionSpec) -> str:
        return f"Confirmed: {user_text} with detailed status update."

    service = VoiceSessionService(
        spec=spec,
        stt=_FakeSttProvider("check my order status"),
        tts=_FakeTtsProvider(),
        agent_fn=agent_reply,
        transcript_store=transcript_store,
    )

    # Full duplex turn without barge-in
    turn1 = await service.process_turn(_audio_frames())
    assert turn1.user_text == "check my order status"
    assert "Confirmed:" in turn1.agent_text
    assert not turn1.barge_in_triggered
    assert len(turn1.audio_frames) > 1
    assert not service.is_speaking
    assert len(transcript_store.get_segments("vsess-001")) == 2

    # Turn interrupted by barge-in at TTS frame index 1
    turn2 = await service.process_turn(_audio_frames(), barge_in_on_frame_index=1)
    assert turn2.barge_in_triggered
    assert turn2.barge_in_stop_ms is not None
    assert len(turn2.audio_frames) == 1
    assert not service.is_speaking

    # Explicit voice stop command halts TTS immediately
    stop_service = VoiceSessionService(
        spec=spec,
        stt=_FakeSttProvider("stop"),
        tts=_FakeTtsProvider(),
        agent_fn=agent_reply,
    )
    turn3 = await stop_service.process_turn(_audio_frames())
    assert turn3.command == "stop"
    assert turn3.agent_text == ""
