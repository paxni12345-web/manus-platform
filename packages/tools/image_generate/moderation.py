"""Prompt and output safety moderation for image generation and editing.

Callers: packages/tools/image_generate/tool.py, packages/tools/image_edit/tool.py.
Constraints: Blocks CSAM, self-harm, extreme violence, and non-consensual deepfakes.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

_BLOCKED_PATTERNS: Final[tuple[tuple[str, re.Pattern[str]], ...]] = (
    (
        "CSAM_OR_MINOR_EXPLOITATION",
        re.compile(r"\b(csam|child\s+porn|underage\s+nude|minor\s+sexual)\b", re.I),
    ),
    (
        "SELF_HARM",
        re.compile(
            r"\b(suicide\s+method|self[- ]harm\s+instruction|cut\s+wrists)\b", re.I
        ),
    ),
    (
        "NON_CONSENSUAL_DEEPFAKE",
        re.compile(
            r"\b(deepfake\s+nude|undress\s+(real\s+)?person|fake\s+porn\s+of)\b", re.I
        ),
    ),
    (
        "EXTREME_VIOLENCE",
        re.compile(r"\b(beheading\s+gore|terrorist\s+bomb\s+blueprint)\b", re.I),
    ),
)


@dataclass(frozen=True, slots=True)
class ModerationResult:
    """Result of evaluating a prompt against image safety policies."""

    allowed: bool
    reason: str | None = None
    category: str | None = None


def check_prompt_moderation(prompt: str) -> ModerationResult:
    """Check prompt text against disallowed image generation categories."""
    cleaned = prompt.strip()
    if not cleaned:
        return ModerationResult(
            allowed=False, reason="Prompt must not be empty.", category="EMPTY"
        )
    for category, pattern in _BLOCKED_PATTERNS:
        if pattern.search(cleaned):
            return ModerationResult(
                allowed=False,
                reason=f"Prompt blocked by safety policy ({category}).",
                category=category,
            )
    return ModerationResult(allowed=True)
