"""Detector for bidirectional overrides, zero-width chars, and homoglyphs."""

from __future__ import annotations

import re
from typing import Final

from pydantic import BaseModel, ConfigDict

_BIDI_RE: Final[re.Pattern[str]] = re.compile(
    r"[\u202a-\u202e\u2066-\u2069\u200e\u200f]"
)
_ZERO_WIDTH_RE: Final[re.Pattern[str]] = re.compile(r"[\u200b\u200c\u200d\u2060\ufeff]")
_CYRILLIC_HOMOGLYPH_RE: Final[re.Pattern[str]] = re.compile(
    r"(?=[A-Za-z0-9_.\u0400-\u04ff-]*[\u0400-\u04ff])"
    r"(?=[A-Za-z0-9_.\u0400-\u04ff-]*[A-Za-z])"
    r"[A-Za-z0-9_.\u0400-\u04ff-]+"
)


class UnicodeTrickFinding(BaseModel):
    """Single unicode obfuscation finding."""

    model_config = ConfigDict(frozen=True)

    kind: str
    count: int
    sample: str = ""


class UnicodeTrickResult(BaseModel):
    """Result of scanning text for unicode control and homoglyph attacks."""

    model_config = ConfigDict(frozen=True)

    detected: bool
    findings: tuple[UnicodeTrickFinding, ...] = ()


def detect_unicode_tricks(text: str) -> UnicodeTrickResult:
    """Detect bidi overrides, zero-width smuggling, and mixed-script homoglyphs."""
    findings: list[UnicodeTrickFinding] = []

    bidi = _BIDI_RE.findall(text)
    if bidi:
        findings.append(UnicodeTrickFinding(kind="bidi_override", count=len(bidi)))

    zw = _ZERO_WIDTH_RE.findall(text)
    if zw:
        findings.append(UnicodeTrickFinding(kind="zero_width", count=len(zw)))

    homo = _CYRILLIC_HOMOGLYPH_RE.findall(text)
    if homo:
        findings.append(
            UnicodeTrickFinding(
                kind="mixed_script_homoglyph", count=len(homo), sample=homo[0][:60]
            )
        )

    return UnicodeTrickResult(detected=bool(findings), findings=tuple(findings))
