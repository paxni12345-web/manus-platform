"""Thai text normalization (sara am, tone marks, ZWSP, Thai/Arabic digits)."""

from __future__ import annotations

import re
import unicodedata
from typing import Final

THAI_DIGITS: Final[str] = "๐๑๒๓๔๕๖๗๘๙"
ARABIC_DIGITS: Final[str] = "0123456789"
_THAI_TO_ARABIC: Final[dict[int, int]] = str.maketrans(THAI_DIGITS, ARABIC_DIGITS)
_ARABIC_TO_THAI: Final[dict[int, int]] = str.maketrans(ARABIC_DIGITS, THAI_DIGITS)

_ABOVE_VOWELS: Final[frozenset[str]] = frozenset("\u0e31\u0e34\u0e35\u0e36\u0e37\u0e47")
_BELOW_VOWELS: Final[frozenset[str]] = frozenset("\u0e38\u0e39\u0e3a")
_TONE_MARKS: Final[frozenset[str]] = frozenset("\u0e48\u0e49\u0e4a\u0e4b")
_TRAILING_SIGNS: Final[frozenset[str]] = frozenset("\u0e4c\u0e4d\u0e4e")
_ZERO_WIDTH_CHARS: Final[frozenset[str]] = frozenset("\u200b\u200c\u200d\ufeff")

_SARA_AE_DOUBLE_E: Final[re.Pattern[str]] = re.compile("\u0e40\u0e40")
_MULTI_SPACE: Final[re.Pattern[str]] = re.compile(r"[ \t]+")


def thai_to_arabic_digits(text: str) -> str:
    """Convert Thai numerals (๐-๙) to ASCII Arabic numerals (0-9)."""
    return text.translate(_THAI_TO_ARABIC)


def arabic_to_thai_digits(text: str) -> str:
    """Convert ASCII Arabic numerals (0-9) to Thai numerals (๐-๙)."""
    return text.translate(_ARABIC_TO_THAI)


def _reorder_combining(cluster: list[str]) -> list[str]:
    """Reorder combining marks: base, below/above vowel, tone, trailing sign."""
    if len(cluster) <= 1:
        return cluster
    base = cluster[0]
    below: list[str] = []
    above: list[str] = []
    tones: list[str] = []
    trailing: list[str] = []
    for ch in cluster[1:]:
        if ch in _BELOW_VOWELS:
            if ch not in below:
                below.append(ch)
        elif ch in _ABOVE_VOWELS:
            if ch not in above:
                above.append(ch)
        elif ch in _TONE_MARKS:
            if ch not in tones:
                tones.append(ch)
        elif ch in _TRAILING_SIGNS:
            if ch not in trailing:
                trailing.append(ch)
        else:
            trailing.append(ch)
    # Keep at most one tone mark (last wins if duplicated) and one above/below
    tone_final = [tones[-1]] if tones else []
    return [base, *below[:1], *above[:1], *tone_final, *trailing]


def normalize_thai(
    text: str,
    *,
    strip_zwsp: bool = True,
    digits: str = "keep",
    collapse_spaces: bool = True,
) -> str:
    """Normalize Thai Unicode text: fix เ+เ->แ, ํ+า->ำ, tone order, ZWSP, digits."""
    if not text:
        return ""
    cleaned = unicodedata.normalize("NFC", text)
    if strip_zwsp:
        cleaned = "".join(ch for ch in cleaned if ch not in _ZERO_WIDTH_CHARS)

    # Fix double sara e (เเ -> แ)
    cleaned = _SARA_AE_DOUBLE_E.sub("\u0e41", cleaned)
    # Fix nikhahit + sara aa -> sara am (ํ + า -> ำ)
    cleaned = cleaned.replace("\u0e4d\u0e32", "\u0e33")
    # Canonicalize tone + nikhahit + sara aa / sara am + tone -> tone + sara am (น้ำ)
    cleaned = re.sub(r"([\u0e48-\u0e4b])\u0e4d\u0e32", "\\1\u0e33", cleaned)
    cleaned = re.sub(r"\u0e4d([\u0e48-\u0e4b])\u0e32", "\\1\u0e33", cleaned)
    cleaned = re.sub(r"\u0e33([\u0e48-\u0e4b])", "\\1\u0e33", cleaned)

    # Reorder combining clusters
    result: list[str] = []
    cluster: list[str] = []
    combining_all = _ABOVE_VOWELS | _BELOW_VOWELS | _TONE_MARKS | _TRAILING_SIGNS
    for ch in cleaned:
        if ch in combining_all and cluster:
            cluster.append(ch)
        else:
            if cluster:
                result.extend(_reorder_combining(cluster))
            cluster = [ch]
    if cluster:
        result.extend(_reorder_combining(cluster))

    out = "".join(result)
    if digits == "arabic":
        out = thai_to_arabic_digits(out)
    elif digits == "thai":
        out = arabic_to_thai_digits(out)
    elif digits != "keep":
        raise ValueError(f"Unsupported digits mode: {digits!r}")

    if collapse_spaces:
        out = _MULTI_SPACE.sub(" ", out).strip()
    return out


__all__ = [
    "ARABIC_DIGITS",
    "THAI_DIGITS",
    "arabic_to_thai_digits",
    "normalize_thai",
    "thai_to_arabic_digits",
]
