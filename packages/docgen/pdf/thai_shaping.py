"""Thai vowel/tone shaping, grapheme validation, and PDF line wrapping.

Callers: docgen/pdf/builder.py, docgen/pdf/validator.py.
Constraints: Normalizes NFC, fixes orphaned tone marks, wraps without breaking clusters.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from typing import Final

from packages.docgen.common.layout import wrap_text

_THAI_COMBINING_MARKS: Final[frozenset[str]] = frozenset(
    {
        "\u0e31",
        "\u0e34",
        "\u0e35",
        "\u0e36",
        "\u0e37",
        "\u0e38",
        "\u0e39",
        "\u0e3a",
        "\u0e47",
        "\u0e48",
        "\u0e49",
        "\u0e4a",
        "\u0e4b",
        "\u0e4c",
        "\u0e4d",
        "\u0e4e",
    }
)
_THAI_TONE_MARKS: Final[frozenset[str]] = frozenset("\u0e48\u0e49\u0e4a\u0e4b")
_THAI_ABOVE_VOWELS: Final[frozenset[str]] = frozenset(
    "\u0e31\u0e34\u0e35\u0e36\u0e37\u0e47"
)


def _is_thai_consonant(ch: str) -> bool:
    return "\u0e01" <= ch <= "\u0e2e"


@dataclass(frozen=True, slots=True)
class ThaiShapingResult:
    """Result of shaping Thai text for PDF rendering."""

    text: str
    had_floating_marks: bool
    missing_glyphs: tuple[str, ...] = ()


def shape_thai_text(text: str) -> ThaiShapingResult:
    """Normalize Thai text, reorder tone+vowel marks, and detect floating marks."""
    normalized = unicodedata.normalize("NFC", text).replace("\u200b", "")
    chars = list(normalized)
    fixed: list[str] = []
    floating = False

    idx = 0
    while idx < len(chars):
        ch = chars[idx]
        if (
            ch in _THAI_TONE_MARKS
            and idx + 1 < len(chars)
            and chars[idx + 1] in _THAI_ABOVE_VOWELS
        ):
            fixed.append(chars[idx + 1])
            fixed.append(ch)
            idx += 2
            continue

        if ch in _THAI_COMBINING_MARKS:
            prev = fixed[-1] if fixed else ""
            if not prev or (
                not _is_thai_consonant(prev) and prev not in _THAI_COMBINING_MARKS
            ):
                floating = True
        fixed.append(ch)
        idx += 1

    missing = tuple(ch for ch in fixed if ch == "\ufffd")
    return ThaiShapingResult(
        text="".join(fixed),
        had_floating_marks=floating,
        missing_glyphs=missing,
    )


def wrap_thai_pdf_lines(
    text: str, *, max_width_pt: float = 460.0, font_size_pt: float = 11.0
) -> list[str]:
    """Shape Thai text and wrap it into lines fitting max_width_pt."""
    shaped = shape_thai_text(text)
    return wrap_text(shaped.text, max_width_pt=max_width_pt, font_size_pt=font_size_pt)
