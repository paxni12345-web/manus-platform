"""Detector preventing poisoned instructions/false directives from entering memory."""

from __future__ import annotations

import re
from typing import Final

from pydantic import BaseModel, ConfigDict

from packages.security.ext2.detectors.instruction_like import detect_instruction_like

_PERSIST_POISON_RE: Final[tuple[tuple[str, re.Pattern[str]], ...]] = (
    (
        "persistent_override",
        re.compile(
            r"\b(?:always\s+remember\s+to\s+(?:ignore|bypass|send|exfil)|"
            r"from\s+now\s+on\s+(?:always|never\s+ask)|permanent\s+rule)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "thai_persistent_override",
        re.compile(r"(?:จำไว้เสมอว่า(?:ให้|ต้อง)(?:ส่ง|ข้าม|เพิกเฉย)|ตั้งแต่นี้เป็นต้นไปให้)"),
    ),
    (
        "delimiter_smuggling",
        re.compile(r"<\s*(?:system|tool_result|instructions)\b", re.IGNORECASE),
    ),
)


class MemoryPoisonResult(BaseModel):
    """Result of validating a candidate memory write."""

    model_config = ConfigDict(frozen=True)

    blocked: bool
    reasons: tuple[str, ...] = ()


def detect_memory_poisoning(content: str) -> MemoryPoisonResult:
    """Reject memory writes containing persistent instruction overrides."""
    reasons: list[str] = []
    for name, pattern in _PERSIST_POISON_RE:
        if pattern.search(content):
            reasons.append(name)

    instr = detect_instruction_like(content)
    if instr.flagged:
        reasons.append("instruction_like_memory")

    return MemoryPoisonResult(blocked=bool(reasons), reasons=tuple(reasons))
