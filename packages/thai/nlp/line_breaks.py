"""Thai word-boundary-aware line wrapping for UI, PDF, and slides."""

from __future__ import annotations

from collections.abc import Iterable

from packages.thai.nlp.segment import segment_words


def wrap_thai_lines(
    text: str,
    max_width: int = 40,
    *,
    custom_words: Iterable[str] = (),
) -> list[str]:
    """Wrap Thai and mixed-script text into lines without splitting inside words."""
    if max_width <= 0:
        raise ValueError("max_width must be positive")
    if not text:
        return []

    lines: list[str] = []
    for paragraph in text.splitlines():
        if not paragraph.strip():
            lines.append("")
            continue
        tokens = segment_words(
            paragraph, custom_words=custom_words, keep_whitespace=True
        )
        current = ""
        for tok in tokens:
            if not current:
                if tok.isspace():
                    continue
                current = tok
            elif len(current) + len(tok) <= max_width:
                current += tok
            else:
                lines.append(current.rstrip())
                current = "" if tok.isspace() else tok
        if current.strip():
            lines.append(current.rstrip())
    return lines


__all__ = ["wrap_thai_lines"]
