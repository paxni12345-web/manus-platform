"""Unit tests for RepairLoopRunner bounded <= 2 rounds and targeted re-checks."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import pytest

from packages.agent_core.verify.checker_registry import CheckerMeta, CheckerRegistry
from packages.agent_core.verify.criteria import CriteriaManager
from packages.agent_core.verify.repair_loop import (
    RepairAttempt,
    RepairLoopRunner,
)
from packages.agent_core.verify.verifier_agent import (
    BlindVerificationInput,
    BlindVerifier,
)
from packages.contracts.verify import (
    CheckOutcome,
    CheckResult,
    CriteriaItem,
    EvidenceRef,
    Verdict,
)


class _RecordingChecker:
    def __init__(self, cid_outcomes: dict[str, list[CheckOutcome]]) -> None:
        self._outcomes = cid_outcomes
        self.calls: list[str] = []

    @property
    def meta(self) -> CheckerMeta:
        return CheckerMeta(id="rec")

    async def check(
        self,
        criterion: CriteriaItem,
        evidence: Sequence[EvidenceRef],
        workspace_root: Path | None = None,
    ) -> CheckResult:
        self.calls.append(criterion.id)
        seq = self._outcomes[criterion.id]
        outcome = seq.pop(0) if len(seq) > 1 else seq[0]
        return CheckResult(
            criterion_id=criterion.id,
            checker="rec",
            outcome=outcome,
            reason=f"{criterion.id} -> {outcome.value}",
            evidence_refs=list(evidence),
        )


class _StubRepairHandler:
    def __init__(self, base_input: BlindVerificationInput) -> None:
        self._base = base_input
        self.targeted_ids_per_round: list[list[str]] = []

    async def repair(
        self,
        failed_criteria: Sequence[CriteriaItem],
        verdict: Verdict,
        round_number: int,
    ) -> RepairAttempt:
        ids = [c.id for c in failed_criteria]
        self.targeted_ids_per_round.append(ids)
        return RepairAttempt(
            fixes_applied=[f"Attempted fix in round {round_number}"],
            changed_criteria_ids=ids,
            updated_input=self._base,
        )


def test_max_rounds_strictly_capped_at_two() -> None:
    verifier = BlindVerifier(CheckerRegistry())
    with pytest.raises(ValueError, match="max_rounds"):
        RepairLoopRunner(verifier, max_rounds=3)
    with pytest.raises(ValueError, match="max_rounds"):
        RepairLoopRunner(verifier, max_rounds=0)


async def test_repair_loop_rechecks_only_failed_items_and_passes() -> None:
    checker = _RecordingChecker(
        {
            "c1": [CheckOutcome.pass_],
            "c2": [CheckOutcome.fail, CheckOutcome.pass_],
        }
    )
    registry = CheckerRegistry()
    registry.register(checker)
    verifier = BlindVerifier(registry, require_evidence=False)

    criteria = CriteriaManager.create(
        "task_1",
        [
            CriteriaItem(id="c1", text="C1", checker="rec"),
            CriteriaItem(id="c2", text="C2", checker="rec"),
        ],
    )
    vin = BlindVerificationInput(
        task_id="task_1",
        user_prompt="Fix c2",
        criteria=criteria,
        evidence_refs=[EvidenceRef(kind="file", path="a.py", snippet="x")],
    )
    handler = _StubRepairHandler(vin)
    runner = RepairLoopRunner(verifier, max_rounds=2)

    result = await runner.run(vin, handler)
    assert result.final_verdict.overall == CheckOutcome.pass_
    assert result.exhausted_rounds is False
    assert len(result.rounds) == 1
    assert handler.targeted_ids_per_round == [["c2"]]
    # c1 checked once initially, c2 checked initially + round 1
    assert checker.calls == ["c1", "c2", "c2"]


async def test_repair_loop_stops_after_two_rounds_and_reports_remaining_failures() -> (
    None
):
    checker = _RecordingChecker({"c1": [CheckOutcome.fail]})
    registry = CheckerRegistry()
    registry.register(checker)
    verifier = BlindVerifier(registry, require_evidence=False)

    criteria = CriteriaManager.create(
        "task_1",
        [CriteriaItem(id="c1", text="C1", checker="rec")],
    )
    vin = BlindVerificationInput(
        task_id="task_1",
        user_prompt="Fix c1",
        criteria=criteria,
    )
    handler = _StubRepairHandler(vin)
    runner = RepairLoopRunner(verifier, max_rounds=2)

    result = await runner.run(vin, handler)
    assert result.final_verdict.overall == CheckOutcome.fail
    assert result.exhausted_rounds is True
    assert len(result.rounds) == 2
    assert result.rounds[-1].round_number == 2
