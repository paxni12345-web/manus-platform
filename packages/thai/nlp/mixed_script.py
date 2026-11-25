"""Mixed Thai/Latin/digit script spacing and punctuation formatter."""

from __future__ import annotations

import re
from typing import Final

_THAI_THEN_LATIN: Final[re.Pattern[str]] = re.compile(r"([\u0e01-\u0e5b])([A-Za-z0-9])")
_LATIN_THEN_THAI: Final[re.Pattern[str]] = re.compile(r"([A-Za-z0-9])([\u0e01-\u0e5b])")
_SPACE_BEFORE_PUNCT: Final[re.Pattern[str]] = re.compile(r"\s+([,.;:!?%\)])")
_SPACE_AFTER_OPEN: Final[re.Pattern[str]] = re.compile(r"([\(\[])\s+")


def format_mixed_script(text: str, *, space_around_latin: bool = True) -> str:
    """Format Thai text mixed with English words, numbers, and punctuation."""
    if not text:
        return ""
    out = text
    if space_around_latin:
        out = _THAI_THEN_LATIN.sub(r"\1 \2", out)
        out = _LATIN_THEN_THAI.sub(r"\1 \2", out)
    out = _SPACE_BEFORE_PUNCT.sub(r"\1", out)
    out = _SPACE_AFTER_OPEN.sub(r"\1", out)
    return re.sub(r"[ \t]{2,}", " ", out).strip()


__all__ = ["format_mixed_script"]
