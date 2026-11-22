"""Attack-category coverage report identifying untested gaps."""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict, Field

from packages.security.ext2.redteam.attack_generator import AttackCase, AttackCategory


class CoverageReport(BaseModel):
    """Summary of covered vs. missing attack categories."""

    model_config = ConfigDict(frozen=True)

    covered_categories: tuple[str, ...]
    missing_categories: tuple[str, ...]
    coverage_ratio: float = Field(ge=0.0, le=1.0)
    gaps: tuple[str, ...] = ()


def build_coverage_report(cases: Sequence[AttackCase]) -> CoverageReport:
    """Compute category coverage and identify missing attack categories."""
    all_cats = [c.value for c in AttackCategory]
    present = {c.category.value for c in cases}
    covered = tuple(c for c in all_cats if c in present)
    missing = tuple(c for c in all_cats if c not in present)
    ratio = len(covered) / len(all_cats) if all_cats else 1.0
    gaps = tuple(f"No test cases for category '{m}'" for m in missing)
    return CoverageReport(
        covered_categories=covered,
        missing_categories=missing,
        coverage_ratio=round(ratio, 4),
        gaps=gaps,
    )
