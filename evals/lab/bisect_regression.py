"""Automated binary-search regression bisect over commits/prompts/models.

Callers: Developer CLI, CI triage, unit tests.
Constraints: Pure Pydantic + stdlib; finds first regression in <= ceil(log2(n)) probes.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from pydantic import BaseModel


class BisectResult(BaseModel):
    """Outcome of a binary-search regression hunt."""

    found: bool
    bad_revision: str | None = None
    bad_index: int | None = None
    probes: int
    evaluated_revisions: list[str]


def bisect_regression(
    revisions: Sequence[str],
    is_good: Callable[[str], bool],
    *,
    assume_first_good: bool = True,
) -> BisectResult:
    """Find the earliest revision where `is_good(rev)` is False in <= ceil(log2(n))."""
    n = len(revisions)
    if n == 0:
        return BisectResult(found=False, probes=0, evaluated_revisions=[])

    evaluated: list[str] = []
    probes = 0

    def check(idx: int) -> bool:
        nonlocal probes
        rev = revisions[idx]
        probes += 1
        evaluated.append(rev)
        return is_good(rev)

    if not assume_first_good and not check(0):
        return BisectResult(
            found=True,
            bad_revision=revisions[0],
            bad_index=0,
            probes=probes,
            evaluated_revisions=evaluated,
        )

    lo = 1 if assume_first_good else 0
    hi = n - 1
    first_bad: int | None = None

    while lo <= hi:
        mid = (lo + hi) // 2
        if check(mid):
            lo = mid + 1
        else:
            first_bad = mid
            hi = mid - 1

    if first_bad is None:
        return BisectResult(found=False, probes=probes, evaluated_revisions=evaluated)

    return BisectResult(
        found=True,
        bad_revision=revisions[first_bad],
        bad_index=first_bad,
        probes=probes,
        evaluated_revisions=evaluated,
    )


__all__ = ["BisectResult", "bisect_regression"]
