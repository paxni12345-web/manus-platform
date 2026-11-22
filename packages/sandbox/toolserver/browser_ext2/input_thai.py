"""Thai text input normalization, IME-safe chunking, and roundtrip verification.

Ensures Thai combining vowels and tone marks (สระ/วรรณยุกต์) stay intact across
standard inputs and contenteditable elements.
Callers: browser_ext2 rich_text_editor, core input actions.
Constraints: ADR-003 compliant.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass

_THAI_COMBINING_RANGE = range(0x0E31, 0x0E4F)
_THAI_COMBINING_CHARS = frozenset(
    {
        "\u0e31",  # MAI HAN-AKAT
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


@dataclass(frozen=True, slots=True)
class ThaiInputPlan:
    """Prepared IME-safe Thai input sequence."""

    normalized_text: str
    clusters: tuple[str, ...]
    target_kind: str  # "input" or "contenteditable"
    valid: bool


def normalize_thai(text: str) -> str:
    """Normalize Thai text to NFC and fix common Sara Am (ำ) decomposition."""
    # Replace NFD Nikhahit + Sara Aa (\u0E4D\u0E32) with composed Sara Am (\u0E33)
    fixed = text.replace("\u0e4d\u0e32", "\u0e33")
    return unicodedata.normalize("NFC", fixed)


def split_thai_clusters(text: str) -> tuple[str, ...]:
    """Group base Thai characters with their following combining vowels/tones."""
    normalized = normalize_thai(text)
    clusters: list[str] = []
    for ch in normalized:
        if ch in _THAI_COMBINING_CHARS and clusters:
            clusters[-1] += ch
        else:
            clusters.append(ch)
    return tuple(clusters)


def prepare_thai_input(
    text: str,
    *,
    contenteditable: bool = False,
) -> ThaiInputPlan:
    """Build an IME-safe cluster sequence for Thai text entry."""
    norm = normalize_thai(text)
    clusters = split_thai_clusters(norm)
    return ThaiInputPlan(
        normalized_text=norm,
        clusters=clusters,
        target_kind="contenteditable" if contenteditable else "input",
        valid=len(norm) > 0,
    )


def verify_thai_roundtrip(expected: str, actual: str) -> bool:
    """Verify typed Thai text matches expected text preserving all tone/vowel marks."""
    return normalize_thai(expected) == normalize_thai(actual)
