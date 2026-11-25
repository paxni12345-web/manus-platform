"""Optional thinking filler phrases when agent response latency exceeds threshold."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class FillerConfig:
    """Configuration for optional latency-masking filler phrases."""

    enabled: bool = True
    delay_ms: int = 700
    lang: str = "th"


_THAI_FILLERS: tuple[str, ...] = (
    "สักครู่นะครับ กำลังตรวจสอบให้ครับ",
    "ขอเวลาสักครู่ครับ",
    "กำลังค้นหาข้อมูลให้สักครู่นะครับ",
)

_EN_FILLERS: tuple[str, ...] = (
    "One moment please, checking that for you.",
    "Let me look that up for you.",
)


class FillerGenerator:
    """Produces brief filler utterances when enabled and wait exceeds delay_ms."""

    def __init__(self, config: FillerConfig | None = None) -> None:
        self.config = config or FillerConfig()
        self._index = 0

    def next_filler(self, elapsed_ms: int) -> str | None:
        """Return a filler phrase if enabled and elapsed_ms >= delay_ms, else None."""
        if not self.config.enabled:
            return None
        if elapsed_ms < self.config.delay_ms:
            return None
        bank = (
            _THAI_FILLERS if self.config.lang.lower().startswith("th") else _EN_FILLERS
        )
        phrase = bank[self._index % len(bank)]
        self._index += 1
        return phrase
