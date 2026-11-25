"""Output truncation and artifact-pointer helpers to prevent context flooding.

Callers: ext2 tools returning large text/logs/tables.
Constraints: Pure helpers; <= 300 LOC.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TruncatedOutput:
    """Bounded output text with truncation metadata and optional artifact pointer."""

    text: str
    truncated: bool
    original_chars: int
    artifact_path: str | None = None


def truncate_output(
    text: str,
    *,
    max_chars: int = 8000,
    artifact_path: str | None = None,
) -> TruncatedOutput:
    """Cap text to max_chars and attach an artifact reference when truncated."""
    if max_chars <= 0:
        raise ValueError("max_chars must be positive")
    total = len(text)
    if total <= max_chars:
        return TruncatedOutput(
            text=text,
            truncated=False,
            original_chars=total,
            artifact_path=artifact_path,
        )

    pointer = f" Full output saved to {artifact_path}." if artifact_path else ""
    notice = f"\n...[truncated {total - max_chars} chars.{pointer}]"
    keep = max(1, max_chars - len(notice))
    bounded = text[:keep] + notice
    return TruncatedOutput(
        text=bounded,
        truncated=True,
        original_chars=total,
        artifact_path=artifact_path,
    )


def summarize_lines(
    text: str,
    *,
    head_lines: int = 40,
    tail_lines: int = 20,
) -> str:
    """Return head and tail lines when text exceeds head_lines + tail_lines."""
    lines = text.splitlines()
    if len(lines) <= head_lines + tail_lines:
        return text
    omitted = len(lines) - head_lines - tail_lines
    head = "\n".join(lines[:head_lines])
    tail = "\n".join(lines[-tail_lines:]) if tail_lines > 0 else ""
    mid = f"\n...[{omitted} lines omitted]...\n"
    return f"{head}{mid}{tail}".strip()


__all__ = ["TruncatedOutput", "summarize_lines", "truncate_output"]
