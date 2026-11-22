"""Checker code_tests_pass: verify recorded test execution evidence shows passing tests.

Callers: BlindVerifier, CheckerRegistry, unit tests.
Constraints: Deterministic, offline-safe, read-only; zero runtime/app imports.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path

from packages.agent_core.verify.checker_registry import CheckerMeta
from packages.contracts.verify import (
    CheckerRisk,
    CheckOutcome,
    CheckResult,
    CriteriaItem,
    EvidenceRef,
)

_TEST_EVIDENCE_KINDS = frozenset(
    {"test_run", "pytest_result", "command_output", "execution"}
)
_FAIL_RE = re.compile(r"\b(\d+)\s+failed\b|\bFAILED\b|\bERROR\b", re.IGNORECASE)
_PASS_RE = re.compile(r"\b(\d+)\s+passed\b|\bOK\b", re.IGNORECASE)


class CodeTestsPassChecker:
    """Verify delivered code tests actually ran and passed based on execution
    evidence."""

    def __init__(self) -> None:
        self._meta = CheckerMeta(
            id="code_tests_pass",
            risk=CheckerRisk.medium,
            est_cost_usd=Decimal("0"),
            timeout_s=15.0,
            description=(
                "Verify recorded test execution evidence confirms all tests pass."
            ),
        )

    @property
    def meta(self) -> CheckerMeta:
        """Return immutable metadata for this checker."""
        return self._meta

    async def check(
        self,
        criterion: CriteriaItem,
        evidence: Sequence[EvidenceRef],
        workspace_root: Path | None = None,
    ) -> CheckResult:
        """Evaluate test run outcomes from criterion params or execution evidence."""
        del workspace_root
        test_results = criterion.params.get("test_results")
        if isinstance(test_results, dict):
            exit_code = test_results.get("exit_code", 0)
            failed = test_results.get("failed", 0)
            passed = test_results.get("passed", 0)
            target = str(test_results.get("target", "tests"))
            if (isinstance(exit_code, int) and exit_code != 0) or (
                isinstance(failed, int) and failed > 0
            ):
                return CheckResult(
                    criterion_id=criterion.id,
                    checker=self._meta.id,
                    outcome=CheckOutcome.fail,
                    reason=f"Tests failed ({failed} failed, exit_code={exit_code}).",
                    location=target,
                    confidence=1.0,
                )
            if isinstance(passed, int) and passed > 0:
                return CheckResult(
                    criterion_id=criterion.id,
                    checker=self._meta.id,
                    outcome=CheckOutcome.pass_,
                    reason=f"All {passed} test(s) passed.",
                    confidence=1.0,
                )

        test_refs = [ev for ev in evidence if ev.kind in _TEST_EVIDENCE_KINDS]
        if not test_refs:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.uncertain,
                reason=(
                    "No test execution evidence provided; cannot confirm tests passed."
                ),
                confidence=0.0,
            )

        for ev in test_refs:
            snippet = ev.snippet.strip()
            loc = ev.path.strip() or f"evidence:{ev.id}"
            if _FAIL_RE.search(snippet):
                return CheckResult(
                    criterion_id=criterion.id,
                    checker=self._meta.id,
                    outcome=CheckOutcome.fail,
                    reason=(
                        f"Test failure recorded in execution output: {snippet[:200]}"
                    ),
                    location=loc,
                    evidence_refs=[ev],
                    confidence=1.0,
                )

        for ev in test_refs:
            if _PASS_RE.search(ev.snippet):
                return CheckResult(
                    criterion_id=criterion.id,
                    checker=self._meta.id,
                    outcome=CheckOutcome.pass_,
                    reason="Recorded test execution evidence shows passing tests.",
                    evidence_refs=[ev],
                    confidence=1.0,
                )

        return CheckResult(
            criterion_id=criterion.id,
            checker=self._meta.id,
            outcome=CheckOutcome.uncertain,
            reason="Test evidence present but contains no clear pass/fail summary.",
            confidence=0.2,
        )


__all__ = ["CodeTestsPassChecker"]
