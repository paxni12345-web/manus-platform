"""Grader validating Thai script integrity, Buddhist Era dates, and vowel placement.

Callers: evals/runner.py and unit tests.
Constraints: Pure Python + stdlib; <140 LOC; zero network calls.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from evals.grader_base import EvalTargetContext, GradeResult, extract_target_text

_THAI_CHAR_RE = re.compile(r"[\u0E00-\u0E7F]")
# Combining Thai marks (sara i/ii/ue/uee, mai han-akat, tone marks, etc.) at word start
_ORPHAN_MARK_RE = re.compile(
    r"(?:^|[\s\u0E00-\u0E7F\W])(?<![\u0E01-\u0E2E])[\u0E31\u0E34-\u0E3A\u0E47-\u0E4E]"
)
_DOUBLE_TONE_RE = re.compile(r"[\u0E48-\u0E4B]{2,}")
_BE_CE_PAIR_RE = re.compile(
    r"(?:พ\.ศ\.?\s*(\d{4}).{0,20}ค\.ศ\.?\s*(\d{4})|ค\.ศ\.?\s*(\d{4}).{0,20}พ\.ศ\.?\s*(\d{4}))"
)


class ThaiCheckGrader:
    """Checks Thai script presence, absence of orphaned marks, and BE/CE consistency."""

    grader_type = "thai_check"

    async def grade(
        self, ctx: EvalTargetContext, params: Mapping[str, Any]
    ) -> GradeResult:
        """Validate Thai typography and optional Buddhist Era (พ.ศ. = ค.ศ. + 543)."""
        text, err = extract_target_text(ctx, params)
        if err is not None:
            return GradeResult(
                grader_type=self.grader_type, passed=False, score=0.0, notes=err
            )

        failures: list[str] = []
        thai_chars = len(_THAI_CHAR_RE.findall(text))
        min_thai = int(params.get("min_thai_chars", 5))
        if thai_chars < min_thai:
            failures.append(f"thai chars {thai_chars} < {min_thai}")

        if _DOUBLE_TONE_RE.search(text):
            failures.append("stacked Thai tone marks detected")

        # Check orphaned combining marks not preceded by a Thai consonant
        for m in re.finditer(r"[\u0E31\u0E34-\u0E3A\u0E47-\u0E4E]", text):
            idx = m.start()
            prev = text[idx - 1] if idx > 0 else ""
            # Allow tone mark after upper/lower vowel if that vowel is after consonant
            if idx > 1 and "\u0e31" <= prev <= "\u0e3a":
                prev = text[idx - 2]
            if not ("\u0e01" <= prev <= "\u0e2e"):
                failures.append(f"orphaned Thai mark at pos {idx}")
                break

        if bool(params.get("check_buddhist_era", False)):
            for m in _BE_CE_PAIR_RE.finditer(text):
                be = int(m.group(1) or m.group(4))
                ce = int(m.group(2) or m.group(3))
                if be != ce + 543:
                    failures.append(f"BE/CE mismatch: {be} != {ce}+543")

        passed = not failures
        return GradeResult(
            grader_type=self.grader_type,
            passed=passed,
            score=1.0 if passed else 0.0,
            notes="thai check passed" if passed else "; ".join(failures),
            details={"thai_chars": thai_chars, "failures": failures},
        )
