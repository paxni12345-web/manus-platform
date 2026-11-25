"""Thai OCR post-processing (floating vowels, duplicate tones, digit confusions)."""

from __future__ import annotations

import re
from typing import Final

from packages.thai.nlp.normalize import normalize_thai

_LEADING_TONE_OR_VOWEL_RE: Final[re.Pattern[str]] = re.compile(
    r"(?:^|\s)([\u0e31\u0e34-\u0e3a\u0e47-\u0e4e]+)"
)
_DUPLICATE_TONE_RE: Final[re.Pattern[str]] = re.compile(r"([\u0e48-\u0e4b])\1+")
_THAI_DIGIT_CONFUSIONS: Final[dict[str, str]] = {
    "o": "0",
    "O": "0",
    "l": "1",
    "I": "1",
}


def postprocess_thai_ocr(text: str, *, fix_numeric_tokens: bool = True) -> str:
    """Clean common Thai OCR artifacts: floating marks, duplicate tones, 0/O, 1/l."""
    if not text:
        return ""
    cleaned = normalize_thai(text, strip_zwsp=True, collapse_spaces=False)
    cleaned = _DUPLICATE_TONE_RE.sub(r"\1", cleaned)
    # Remove floating combining marks at start of line/token
    cleaned = _LEADING_TONE_OR_VOWEL_RE.sub(
        lambda m: m.group(0).replace(m.group(1), ""), cleaned
    )
    # Fix common OCR confusion: ำ read as ํา or space+ำ
    cleaned = re.sub(r"\s+\u0e33", "\u0e33", cleaned)

    if fix_numeric_tokens:
        tokens = cleaned.split(" ")
        fixed_tokens: list[str] = []
        for tok in tokens:
            if tok and any(ch.isdigit() for ch in tok):
                fixed = "".join(_THAI_DIGIT_CONFUSIONS.get(ch, ch) for ch in tok)
                fixed_tokens.append(fixed)
            else:
                fixed_tokens.append(tok)
        cleaned = " ".join(fixed_tokens)

    return re.sub(r"[ \t]+", " ", cleaned).strip()


__all__ = ["postprocess_thai_ocr"]
