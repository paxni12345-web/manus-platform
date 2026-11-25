"""Bilingual Thai/English voice control command detector."""

from __future__ import annotations

from typing import Literal

VoiceCommand = Literal["stop", "repeat", "slower", "faster", "cancel_task"]

_COMMAND_PATTERNS: tuple[tuple[VoiceCommand, tuple[str, ...]], ...] = (
    (
        "cancel_task",
        ("ยกเลิกงาน", "ยกเลิกคำสั่ง", "cancel task", "abort task"),
    ),
    (
        "stop",
        ("หยุด", "พอแล้ว", "เงียบ", "stop", "be quiet", "shut up"),
    ),
    (
        "repeat",
        ("พูดซ้ำ", "ซ้ำอีกครั้ง", "ขออีกครั้ง", "repeat", "say again"),
    ),
    (
        "slower",
        ("ช้าลง", "พูดช้าลง", "ช้าหน่อย", "slower", "speak slower"),
    ),
    (
        "faster",
        ("เร็วขึ้น", "พูดเร็วขึ้น", "faster", "speak faster"),
    ),
)


def detect_voice_command(text: str) -> VoiceCommand | None:
    """Detect a voice control command in Thai or English text."""
    normalized = text.strip().lower()
    if not normalized:
        return None
    for command, phrases in _COMMAND_PATTERNS:
        if any(phrase in normalized for phrase in phrases):
            return command
    return None
