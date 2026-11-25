"""Duplex voice conversation session orchestrating STT -> agent -> TTS with barge-in."""

from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass, field

from packages.contracts.realtime import (
    RecordingConsentStatus,
    TranscriptSegment,
    VoiceSessionSpec,
)
from packages.realtime.audio.frames import AudioFrame
from packages.realtime.audio.vad import VoiceActivityDetector
from packages.realtime.stt.base import SttConfig, SttProvider
from packages.realtime.tts.base import TtsConfig, TtsProvider
from packages.realtime.voice.commands import VoiceCommand, detect_voice_command
from packages.realtime.voice.consent import (
    ConsentState,
    OrgConsentPolicy,
    VoiceConsentManager,
)
from packages.realtime.voice.latency_budget import LatencyBudgetTracker
from packages.realtime.voice.transcript_store import TranscriptStore
from packages.realtime.voice.turn_taking import TurnTakingPolicy

AgentReplyFn = Callable[[str, VoiceSessionSpec], Awaitable[str]]


@dataclass(slots=True)
class VoiceTurnResult:
    """Result of processing a single duplex voice turn."""

    user_text: str
    agent_text: str
    command: VoiceCommand | None = None
    barge_in_triggered: bool = False
    barge_in_stop_ms: float | None = None
    audio_frames: list[AudioFrame] = field(default_factory=list)


class VoiceSessionService:
    """Manages a duplex voice session with STT, agent callback, TTS, and barge-in."""

    def __init__(
        self,
        spec: VoiceSessionSpec,
        stt: SttProvider,
        tts: TtsProvider,
        agent_fn: AgentReplyFn,
        *,
        vad: VoiceActivityDetector | None = None,
        turn_policy: TurnTakingPolicy | None = None,
        consent_manager: VoiceConsentManager | None = None,
        transcript_store: TranscriptStore | None = None,
        latency_tracker: LatencyBudgetTracker | None = None,
    ) -> None:
        self.spec = spec
        self.stt = stt
        self.tts = tts
        self.agent_fn = agent_fn
        self.vad = vad or VoiceActivityDetector()
        self.turn_policy = turn_policy or TurnTakingPolicy()
        self.consent_manager = consent_manager or VoiceConsentManager()
        self.transcript_store = transcript_store or TranscriptStore()
        self.latency_tracker = latency_tracker or LatencyBudgetTracker()
        self._speaking = False
        self._barge_in_event = asyncio.Event()
        self._barge_in_requested_at: float | None = None

    @property
    def is_speaking(self) -> bool:
        """Return True while TTS playback is active."""
        return self._speaking

    def _is_barge_in_active(self) -> bool:
        return self._barge_in_event.is_set()

    def trigger_barge_in(self) -> None:
        """Interrupt active TTS playback immediately."""
        self._barge_in_requested_at = time.monotonic()
        self._barge_in_event.set()
        self._speaking = False

    def _record_segment(
        self, speaker: str, text: str, start_ms: int, end_ms: int, confidence: float
    ) -> None:
        state = ConsentState(
            status=self.spec.consent,
            announced=self.spec.ai_disclosure_acknowledged,
        )
        if not self.consent_manager.can_record(state, OrgConsentPolicy()):
            return
        if self.spec.consent != RecordingConsentStatus.granted:
            return
        self.transcript_store.add_segment(
            TranscriptSegment(
                session_id=self.spec.session_id,
                speaker=speaker,
                start_ms=start_ms,
                end_ms=end_ms,
                text=text,
                confidence=confidence,
                lang=self.spec.lang,
            )
        )

    def _elapsed_barge_in_ms(self) -> float | None:
        if self._barge_in_requested_at is None:
            return None
        return (time.monotonic() - self._barge_in_requested_at) * 1000.0

    async def process_turn(
        self,
        frames: AsyncIterator[AudioFrame],
        barge_in_on_frame_index: int | None = None,
    ) -> VoiceTurnResult:
        """Run one STT -> agent -> TTS turn, halting TTS on barge-in."""
        self._barge_in_event.clear()
        self._barge_in_requested_at = None

        t0 = time.monotonic()
        finals: list[str] = []
        last_conf = 1.0
        last_start = 0
        last_end = 0
        async for ev in self.stt.stream(
            frames, SttConfig(lang=self.spec.lang, sample_rate=16000)
        ):
            if ev.is_final and ev.text.strip():
                finals.append(ev.text.strip())
                last_conf = ev.confidence
                last_start = ev.start_ms
                last_end = ev.end_ms
        self.latency_tracker.record("stt", (time.monotonic() - t0) * 1000.0)

        user_text = " ".join(finals).strip()
        if not user_text:
            return VoiceTurnResult(user_text="", agent_text="")

        self._record_segment("user", user_text, last_start, last_end, last_conf)
        cmd = detect_voice_command(user_text)
        if cmd in ("stop", "cancel_task"):
            self.trigger_barge_in()
            return VoiceTurnResult(user_text=user_text, agent_text="", command=cmd)

        t_llm = time.monotonic()
        agent_text = await self.agent_fn(user_text, self.spec)
        self.latency_tracker.record("llm", (time.monotonic() - t_llm) * 1000.0)
        self._record_segment("assistant", agent_text, last_end, last_end + 100, 1.0)

        t_tts = time.monotonic()
        self._speaking = True
        out_frames: list[AudioFrame] = []
        barge_in_triggered = False
        barge_in_stop_ms: float | None = None
        idx = 0
        tts_cfg = TtsConfig(voice=self.spec.voice, lang=self.spec.lang)
        async for audio_frame in self.tts.synth_stream(
            agent_text, voice=self.spec.voice, config=tts_cfg
        ):
            if barge_in_on_frame_index is not None and idx == barge_in_on_frame_index:
                self.trigger_barge_in()
            if self._barge_in_event.is_set():
                barge_in_triggered = True
                barge_in_stop_ms = self._elapsed_barge_in_ms()
                break
            out_frames.append(audio_frame)
            idx += 1
        self._speaking = False
        self.latency_tracker.record("tts", (time.monotonic() - t_tts) * 1000.0)

        return VoiceTurnResult(
            user_text=user_text,
            agent_text=agent_text,
            command=cmd,
            barge_in_triggered=barge_in_triggered,
            barge_in_stop_ms=barge_in_stop_ms,
            audio_frames=out_frames,
        )
