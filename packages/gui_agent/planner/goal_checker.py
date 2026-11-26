"""Evidence-based goal completion checker for GUI tasks."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from pydantic import BaseModel, ConfigDict


class GoalCriterion(BaseModel):
    """Observable evidence required before declaring a GUI task complete."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    required_ocr_substrings: tuple[str, ...] = ()
    required_a11y_names: tuple[str, ...] = ()
    required_files: tuple[Path, ...] = ()


class GoalCheckResult(BaseModel):
    """Outcome of checking goal completion against current screen and artifacts."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    achieved: bool
    matched_evidence: tuple[str, ...] = ()
    missing_evidence: tuple[str, ...] = ()


class GoalChecker:
    """Verifies goal completion using concrete screen/file evidence only."""

    def check(
        self,
        criterion: GoalCriterion,
        *,
        ocr_text: str = "",
        a11y_names: Sequence[str] = (),
    ) -> GoalCheckResult:
        """Return achieved=True only when all required evidence is verified."""
        has_any_criterion = bool(
            criterion.required_ocr_substrings
            or criterion.required_a11y_names
            or criterion.required_files
        )
        if not has_any_criterion:
            return GoalCheckResult(
                achieved=False,
                missing_evidence=("no_goal_criteria_specified",),
            )

        ocr_lower = ocr_text.lower()
        a11y_lower = {name.lower() for name in a11y_names}
        matched: list[str] = []
        missing: list[str] = []

        for sub in criterion.required_ocr_substrings:
            if sub.lower() in ocr_lower:
                matched.append(f"ocr:{sub}")
            else:
                missing.append(f"ocr:{sub}")

        for name in criterion.required_a11y_names:
            if name.lower() in a11y_lower:
                matched.append(f"a11y:{name}")
            else:
                missing.append(f"a11y:{name}")

        for path in criterion.required_files:
            if path.is_file() and path.stat().st_size > 0:
                matched.append(f"file:{path}")
            else:
                missing.append(f"file:{path}")

        return GoalCheckResult(
            achieved=len(missing) == 0,
            matched_evidence=tuple(matched),
            missing_evidence=tuple(missing),
        )
