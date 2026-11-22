"""Fact cross-check: flag key numeric claims backed by fewer than 2 sources.

Callers: agent_core/quality/self_check.py.
Constraints: Single-source figures are flagged unless explicitly marked single-source.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class FactClaim:
    """A numeric or key factual claim paired with its supporting source URLs."""

    statement: str
    sources: tuple[str, ...]
    marked_single_source: bool = False


@dataclass(slots=True)
class FactCrossCheckResult:
    """Outcome of cross-checking key numeric claims across sources."""

    ok: bool
    single_source_claims: list[str] = field(default_factory=list)


def cross_check_facts(
    claims: Sequence[FactClaim], *, min_sources: int = 2
) -> FactCrossCheckResult:
    """Flag claims whose distinct source count is below min_sources."""
    flagged: list[str] = []
    for claim in claims:
        distinct = {s.strip() for s in claim.sources if s.strip()}
        if len(distinct) < min_sources and not claim.marked_single_source:
            flagged.append(claim.statement)
    return FactCrossCheckResult(ok=len(flagged) == 0, single_source_claims=flagged)
