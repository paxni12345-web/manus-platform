"""Language-aware turn endpointing using VAD + trailing transcript cues."""

from __future__ import annotations

from dataclasses import dataclass

from packages.realtime.audio.frames import AudioFrame
from packages.realtime.audio.vad import VoiceActivityDetector

_THAI_FINAL_PARTICLES: tuple[str, ...] = (
    "ครับ",
    "ค่ะ",
    "คะ",
    "นะ",
    "นะคะ",
    "นะครับ",
    "จ๊ะ",
    "จ้า",
    "เลย",
    "ด้วย",
)

_THAI_CONTINUATION_WORDS: tuple[str, ...] = (
    "และ",
    "หรือ",
    "แต่",
    "เพราะ",
    "ที่",
    "ซึ่ง",
    "ว่า",
    "ถ้า",
    "กับ",
    "แล้วก็",
)

_EN_CONTINUATION_WORDS: tuple[str, ...] = (
    "and",
    "or",
    "but",
    "because",
    "that",
    "which",
    "if",
    "with",
    "so",
)


@dataclass(slots=True)
class EndpointConfig:
    """Configuration for language-aware endpoint detection."""

    lang: str = "th"
    base_silence_ms: int = 600
    thai_pause_tolerance_ms: int = 950
    min_speech_ms: int = 120
    final_particle_reduction_ms: int = 300
    continuation_extension_ms: int = 400


@dataclass(frozen=True, slots=True)
class EndpointDecision:
    """Outcome of evaluating current audio frame and partial transcript."""

    should_end: bool
    reason: str
    silence_ms: int
    speech_ms: int


class EndpointDetector:
    """Detects end-of-utterance without cutting off mid-sentence pauses."""

    def __init__(
        self,
        config: EndpointConfig | None = None,
        vad: VoiceActivityDetector | None = None,
    ) -> None:
        self.config = config or EndpointConfig()
        self.vad = vad or VoiceActivityDetector()
        self._speech_ms: int = 0
        self._silence_ms: int = 0
        self._had_speech: bool = False

    def reset(self) -> None:
        """Reset accumulated speech and silence counters."""
        self._speech_ms = 0
        self._silence_ms = 0
        self._had_speech = False
        self.vad.reset()

    def _effective_threshold_ms(self, partial_text: str) -> int:
        lang = self.config.lang.lower()
        base = (
            self.config.thai_pause_tolerance_ms
            if lang.startswith("th")
            else self.config.base_silence_ms
        )
        stripped = partial_text.strip()
        if not stripped:
            return base

        if stripped.endswith((".", "?", "!", "ฯ")):
            return max(250, base - self.config.final_particle_reduction_ms)

        if lang.startswith("th"):
            if any(stripped.endswith(p) for p in _THAI_FINAL_PARTICLES):
                return max(300, base - self.config.final_particle_reduction_ms)
            if any(stripped.endswith(c) for c in _THAI_CONTINUATION_WORDS):
                return base + self.config.continuation_extension_ms
        else:
            last_word = stripped.lower().split()[-1]
            if last_word in _EN_CONTINUATION_WORDS:
                return base + self.config.continuation_extension_ms
        return base

    def update(self, frame: AudioFrame, partial_text: str = "") -> EndpointDecision:
        """Feed an AudioFrame and optional partial transcript to check endpointing."""
        dur_ms = max(1, round(frame.duration_ms))
        vad_res = self.vad.process(frame)
        if vad_res.is_speech:
            self._had_speech = True
            self._speech_ms += dur_ms
            self._silence_ms = 0
            return EndpointDecision(
                should_end=False,
                reason="speech_active",
                silence_ms=0,
                speech_ms=self._speech_ms,
            )

        if not self._had_speech:
            return EndpointDecision(
                should_end=False,
                reason="waiting_for_speech",
                silence_ms=0,
                speech_ms=0,
            )

        self._silence_ms += dur_ms
        if self._speech_ms < self.config.min_speech_ms:
            return EndpointDecision(
                should_end=False,
                reason="speech_too_short",
                silence_ms=self._silence_ms,
                speech_ms=self._speech_ms,
            )

        threshold = self._effective_threshold_ms(partial_text)
        if self._silence_ms >= threshold:
            return EndpointDecision(
                should_end=True,
                reason="silence_threshold_reached",
                silence_ms=self._silence_ms,
                speech_ms=self._speech_ms,
            )

        return EndpointDecision(
            should_end=False,
            reason="pause_within_tolerance",
            silence_ms=self._silence_ms,
            speech_ms=self._speech_ms,
        )
