"""Thai-aware word segmentation, line wrapping, and box geometry helpers.

Callers: docgen/common/validators, docgen/pptx, docgen/pdf.
Constraints: Handles Thai combining marks and syllable breaks without external deps.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

_THAI_LEADING_VOWELS: Final[frozenset[str]] = frozenset(
    "\u0e40\u0e41\u0e42\u0e43\u0e44"
)
_THAI_COMBINING: Final[frozenset[str]] = frozenset(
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


@dataclass(frozen=True, slots=True)
class Box:
    """Rectangular layout region in typographic points."""

    x: float
    y: float
    width: float
    height: float


def is_thai_char(ch: str) -> bool:
    """Return True if ch lies in the Unicode Thai block (U+0E00..U+0E7F)."""
    return len(ch) == 1 and 0x0E00 <= ord(ch) <= 0x0E7F


def _grapheme_clusters(text: str) -> list[str]:
    """Group base characters with any following Thai combining marks."""
    clusters: list[str] = []
    for ch in text:
        if clusters and ch in _THAI_COMBINING:
            clusters[-1] += ch
        else:
            clusters.append(ch)
    return clusters


def segment_thai_words(text: str) -> list[str]:
    """Split text into wrappable tokens, respecting Thai grapheme clusters."""
    if not text:
        return []
    tokens: list[str] = []
    buf: list[str] = []
    clusters = _grapheme_clusters(text)
    for idx, cluster in enumerate(clusters):
        base = cluster[0]
        if base.isspace() or base == "\u200b":
            if buf:
                tokens.append("".join(buf))
                buf.clear()
            if base != "\u200b":
                tokens.append(cluster)
            continue
        if is_thai_char(base):
            if base in _THAI_LEADING_VOWELS and buf:
                tokens.append("".join(buf))
                buf.clear()
            buf.append(cluster)
            # Break between Thai syllables when a cluster is followed by a leading vowel
            # or after 4+ Thai clusters without spaces so long Thai runs wrap cleanly.
            if len(buf) >= 4 and idx + 1 < len(clusters):
                nxt = clusters[idx + 1][0]
                if is_thai_char(nxt) and nxt not in _THAI_COMBINING:
                    tokens.append("".join(buf))
                    buf.clear()
        else:
            if buf and is_thai_char(buf[-1][0]):
                tokens.append("".join(buf))
                buf.clear()
            buf.append(cluster)
    if buf:
        tokens.append("".join(buf))
    return tokens


def estimate_text_width_pt(text: str, font_size_pt: float) -> float:
    """Estimate rendered line width in points using average glyph advance."""
    clusters = _grapheme_clusters(text)
    width = 0.0
    for cluster in clusters:
        base = cluster[0]
        if base == " ":
            width += font_size_pt * 0.28
        elif is_thai_char(base):
            width += font_size_pt * 0.52
        else:
            width += font_size_pt * 0.55
    return width


def wrap_text(text: str, max_width_pt: float, font_size_pt: float = 12.0) -> list[str]:
    """Wrap text into lines fitting within max_width_pt, supporting Thai."""
    if max_width_pt <= 0:
        raise ValueError("max_width_pt must be strictly positive")
    lines: list[str] = []
    for paragraph in text.splitlines() or [""]:
        if not paragraph:
            lines.append("")
            continue
        tokens = segment_thai_words(paragraph)
        current = ""
        for token in tokens:
            if token.isspace() and not current:
                continue
            candidate = current + token
            if (
                current
                and estimate_text_width_pt(candidate, font_size_pt) > max_width_pt
            ):
                lines.append(current.rstrip())
                current = "" if token.isspace() else token
            else:
                current = candidate
        if current or not lines:
            lines.append(current.rstrip())
    return lines


def estimate_text_height_pt(
    text: str,
    max_width_pt: float,
    font_size_pt: float = 12.0,
    line_height: float = 1.35,
) -> float:
    """Estimate total vertical height in points for wrapped text."""
    wrapped = wrap_text(text, max_width_pt, font_size_pt=font_size_pt)
    return len(wrapped) * font_size_pt * line_height
