"""Conflict detector identifying skills with overlapping triggers.

Callers: Skill catalog CI checks and authoring tools.
Constraints: Pure Python; <= 300 LOC.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from packages.contracts.skill import SkillManifest

_TOKEN_RE = re.compile(r"[a-z0-9\u0E00-\u0E7F]+", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class TriggerConflict:
    """Detected trigger overlap between two distinct skills."""

    skill_a: str
    skill_b: str
    overlapping_triggers: tuple[str, ...]
    reason: str


def _norm(text: str) -> str:
    return " ".join(text.lower().split())


def _token_set(triggers: Sequence[str]) -> set[str]:
    tokens: set[str] = set()
    for t in triggers:
        tokens.update(tok.lower() for tok in _TOKEN_RE.findall(t))
    return tokens


def detect_trigger_conflicts(
    manifests: Sequence[SkillManifest],
    *,
    similarity_threshold: float = 0.8,
) -> list[TriggerConflict]:
    """Detect exact and near-duplicate trigger overlaps across manifests."""
    conflicts: list[TriggerConflict] = []
    ordered = sorted(manifests, key=lambda m: m.name)
    for i, a in enumerate(ordered):
        trigs_a = {_norm(t) for t in a.triggers if _norm(t)}
        toks_a = _token_set(a.triggers)
        for b in ordered[i + 1 :]:
            trigs_b = {_norm(t) for t in b.triggers if _norm(t)}
            exact = sorted(trigs_a & trigs_b)
            if exact:
                conflicts.append(
                    TriggerConflict(
                        skill_a=a.name,
                        skill_b=b.name,
                        overlapping_triggers=tuple(exact),
                        reason="exact trigger overlap",
                    )
                )
                continue
            toks_b = _token_set(b.triggers)
            union = toks_a | toks_b
            if union:
                jaccard = len(toks_a & toks_b) / len(union)
                if jaccard >= similarity_threshold:
                    conflicts.append(
                        TriggerConflict(
                            skill_a=a.name,
                            skill_b=b.name,
                            overlapping_triggers=tuple(sorted(toks_a & toks_b)),
                            reason=f"high trigger token similarity ({jaccard:.2f})",
                        )
                    )
    return conflicts


__all__ = ["TriggerConflict", "detect_trigger_conflicts"]
