"""Unit tests for BlindVerificationInput isolation and BlindVerifier honesty."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import pytest
from pydantic import ValidationError

from packages.agent_core.verify.checker_registry import CheckerMeta, CheckerRegistry
from packages.agent_core.verify.criteria import CriteriaManager
from packages.agent_core.verify.verifier_agent import (
    BlindVerificationInput,
    BlindVerifier,
)
from packages.contracts.verify import (
    CheckOutcome,
    CheckResult,
    CriteriaItem,
    EvidenceRef,
)


class _AlwaysFailPytestChecker:
    @property
    def meta(self) -> CheckerMeta:
        return CheckerMeta(id="pytest_pass")

    async def check(
        self,
        criterion: CriteriaItem,
        evidence: Sequence[EvidenceRef],
        workspace_root: Path | None = None,
    ) -> CheckResult:
        return CheckResult(
            criterion_id=criterion.id,
            checker="pytest_pass",
            outcome=CheckOutcome.fail,
            reason="2 tests failed in pytest output",
            evidence_refs=list(evidence),
        )


def test_blind_verification_input_rejects_cot_transcript_and_claims() -> None:
    criteria = CriteriaManager.create(
        "task_1",
        [CriteriaItem(id="c1", text="Tests pass", checker="pytest_pass")],
    )
    with pytest.raises(ValidationError):
        BlindVerificationInput(
            task_id="task_1",
            user_prompt="Run tests",
            criteria=criteria,
            deliverables=["report.md"],
            evidence_refs=[],
            chat_transcript="Agent: all tests passed!",  # type: ignore[call-arg]
        )

    with pytest.raises(ValidationError):
        BlindVerificationInput(
            task_id="task_1",
            user_prompt="Run tests",
            criteria=criteria,
            agent_claims="All tests passed",  # type: ignore[call-arg]
        )


async def test_agent_claim_does_not_trick_blind_verifier_when_evidence_fails() -> None:
    registry = CheckerRegistry()
    registry.register(_AlwaysFailPytestChecker())
    verifier = BlindVerifier(registry)

    criteria = CriteriaManager.create(
        "task_1",
        [CriteriaItem(id="c1", text="Tests pass", checker="pytest_pass")],
    )
    # Even if deliverables or prompt contain "all tests passed", failing evidence fails.
    vin = BlindVerificationInput(
        task_id="task_1",
        user_prompt="Agent says: all tests passed!",
        criteria=criteria,
        deliverables=["all tests passed"],
        evidence_refs=[
            EvidenceRef(
                kind="tool_output",
                path="pytest",
                snippet="FAILED test_math.py::test_add",
            )
        ],
    )
    verdict = await verifier.verify(vin)
    assert verdict.overall == CheckOutcome.fail


async def test_missing_evidence_yields_uncertain_despite_claim() -> None:
    registry = CheckerRegistry()
    registry.register(_AlwaysFailPytestChecker())
    verifier = BlindVerifier(registry, require_evidence=True)

    criteria = CriteriaManager.create(
        "task_1",
        [CriteriaItem(id="c1", text="Tests pass", checker="pytest_pass")],
    )
    vin = BlindVerificationInput(
        task_id="task_1",
        user_prompt="all tests passed",
        criteria=criteria,
        deliverables=["all tests passed"],
        evidence_refs=[],
    )
    verdict = await verifier.verify(vin)
    assert verdict.overall == CheckOutcome.uncertain
