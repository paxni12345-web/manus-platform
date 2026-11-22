"""Unit tests for aggregate_verdict and Verdict round-trip serialization."""

from __future__ import annotations

from packages.agent_core.verify.criteria import CriteriaManager
from packages.agent_core.verify.verdict import aggregate_verdict
from packages.contracts.verify import (
    CheckOutcome,
    CheckResult,
    CriteriaItem,
    EvidenceRef,
    Verdict,
)


def _res(cid: str, outcome: CheckOutcome, *, reason: str = "checked") -> CheckResult:
    return CheckResult(
        criterion_id=cid,
        checker="dummy",
        outcome=outcome,
        reason=reason,
        evidence_refs=[EvidenceRef(id=f"ev_{cid}", kind="file", path="a.txt")],
    )


def test_aggregate_verdict_precedence_and_round_trip() -> None:
    criteria = CriteriaManager.create(
        "task_1",
        [
            CriteriaItem(id="c1", text="Req 1", checker="dummy", required=True),
            CriteriaItem(id="c2", text="Req 2", checker="dummy", required=True),
            CriteriaItem(id="c3", text="Opt 3", checker="dummy", required=False),
        ],
    )

    # All required pass (even if optional fails) -> pass_
    v_pass = aggregate_verdict(
        [
            _res("c1", CheckOutcome.pass_),
            _res("c2", CheckOutcome.pass_),
            _res("c3", CheckOutcome.fail, reason="opt failed"),
        ],
        criteria,
    )
    assert v_pass.overall == CheckOutcome.pass_
    assert len(v_pass.per_item) == 3

    # Any required uncertain (no fail) -> uncertain
    v_uncertain = aggregate_verdict(
        [
            _res("c1", CheckOutcome.pass_),
            _res("c2", CheckOutcome.uncertain, reason="missing data"),
        ],
        criteria,
    )
    assert v_uncertain.overall == CheckOutcome.uncertain

    # Any required fail overrides uncertain -> fail
    v_fail = aggregate_verdict(
        [
            _res("c1", CheckOutcome.fail, reason="syntax error"),
            _res("c2", CheckOutcome.uncertain, reason="missing"),
        ],
        criteria,
    )
    assert v_fail.overall == CheckOutcome.fail
    assert len(v_fail.suggested_fixes) == 3  # c1 fail, c2 uncertain, c3 missing

    # Round-trip JSON serialization
    raw = v_fail.model_dump_json()
    restored = Verdict.model_validate_json(raw)
    assert restored == v_fail


def test_missing_required_result_yields_uncertain() -> None:
    criteria = CriteriaManager.create(
        "task_1",
        [CriteriaItem(id="c1", text="Req 1", checker="dummy", required=True)],
    )
    verdict = aggregate_verdict([], criteria)
    assert verdict.overall == CheckOutcome.uncertain
    assert verdict.per_item[0].outcome == CheckOutcome.uncertain
