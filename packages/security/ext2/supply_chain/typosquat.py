"""Typosquatting detector for package and skill names."""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict


class TyposquatMatch(BaseModel):
    """Detected typosquatting similarity against a known trusted package/skill."""

    model_config = ConfigDict(frozen=True)

    candidate: str
    similar_to: str
    distance: int


def _levenshtein(a: str, b: str) -> int:
    if len(a) < len(b):
        return _levenshtein(b, a)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a):
        curr = [i + 1]
        for j, cb in enumerate(b):
            cost = 0 if ca == cb else 1
            curr.append(min(curr[-1] + 1, prev[j + 1] + 1, prev[j] + cost))
        prev = curr
    return prev[-1]


def detect_typosquat(
    candidate: str,
    known_names: Sequence[str],
    *,
    max_distance: int = 2,
) -> TyposquatMatch | None:
    """Return TyposquatMatch if candidate closely mimics a known name."""
    cand_norm = candidate.strip().lower()
    if not cand_norm:
        return None
    for known in known_names:
        known_norm = known.strip().lower()
        if cand_norm == known_norm:
            return None
        dist = _levenshtein(cand_norm, known_norm)
        if 1 <= dist <= max_distance:
            return TyposquatMatch(candidate=candidate, similar_to=known, distance=dist)
    return None
