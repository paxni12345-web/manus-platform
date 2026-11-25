"""DLP classifiers package and shared classifier contracts."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from typing import Literal, Protocol


@dataclass(frozen=True, slots=True)
class ClassifierMatch:
    """Redacted match produced by a DLP classifier; never holds raw sensitive text."""

    category: str
    start_offset: int
    end_offset: int
    value_hash: str
    redacted_preview: str = "[REDACTED]"
    confidence: float = 1.0
    severity: Literal["low", "medium", "high", "critical"] = "high"


class DlpClassifier(Protocol):
    """Protocol implemented by all DLP classifiers."""

    def classify(self, text: str) -> list[ClassifierMatch]:
        """Scan text and return redacted ClassifierMatch findings."""
        ...


def hash_sensitive(value: str) -> str:
    """Return a SHA-256 hex digest of a matched sensitive value."""
    return sha256(value.encode("utf-8")).hexdigest()


def make_match(
    category: str,
    text: str,
    start: int,
    end: int,
    *,
    severity: Literal["low", "medium", "high", "critical"] = "high",
    confidence: float = 1.0,
) -> ClassifierMatch:
    """Build a ClassifierMatch from span offsets without retaining raw text."""
    raw = text[start:end]
    preview = f"[REDACTED:{category}]"[:64]
    return ClassifierMatch(
        category=category,
        start_offset=start,
        end_offset=end,
        value_hash=hash_sensitive(raw),
        redacted_preview=preview,
        confidence=confidence,
        severity=severity,
    )


__all__ = ["ClassifierMatch", "DlpClassifier", "hash_sensitive", "make_match"]
