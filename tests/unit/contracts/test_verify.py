"""Unit tests for E30 verification contracts and JSON round-trip invariants.

Target: packages/contracts/verify.py.
Constraints: Validates enums, Decimal Money rules, UTC datetimes, and JSON round-trips.
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from pydantic import ValidationError

from packages.contracts.verify import (
    AcceptanceCriteria,
    CheckerRisk,
    CheckOutcome,
    CheckResult,
    CriteriaEditor,
    CriteriaItem,
    DisagreementAction,
    EvidenceRef,
    RepairRound,
    Verdict,
    VerificationRun,
)

pytestmark = pytest.mark.unit


def test_verification_run_json_round_trip_and_enum_values() -> None:
    """All E30 verification models serialize and deserialize cleanly via JSON."""
    ev = EvidenceRef(
        kind="file",
        path="outputs/report.pdf",
        sha256="abc123",
        snippet="ยอดรวม 1,250 บาท",
        byte_size=4096,
    )
    item = CriteriaItem(
        id="c1",
        text="ไฟล์ PDF ไม่ว่างและตัวเลขตรงตาราง",
        checker="numeric_recompute",
        required=True,
        weight=2.0,
        params={"tolerance": "0.01"},
        edited_by=CriteriaEditor.user,
        locked=True,
    )
    criteria = AcceptanceCriteria(
        task_id="01JVERIFYTASK0000000000001",
        version=2,
        items=[item],
        updated_by=CriteriaEditor.user,
    )
    res = CheckResult(
        criterion_id="c1",
        checker="numeric_recompute",
        outcome=CheckOutcome.fail,
        reason="Sum mismatch: expected 1250, got 1200",
        evidence_refs=[ev],
        location="outputs/report.pdf#p2",
        confidence=0.95,
        cost_usd=Decimal("0.0025"),
        elapsed_ms=42,
    )
    v1 = Verdict(
        overall=CheckOutcome.fail,
        per_item=[res],
        evidence_refs=[ev],
        suggested_fixes=["Recompute total row in report.pdf"],
    )
    v2 = Verdict(
        overall=CheckOutcome.pass_,
        per_item=[res.model_copy(update={"outcome": CheckOutcome.pass_})],
        evidence_refs=[ev],
        summary="ตรวจ 1 ข้อ ผ่าน 1 ข้อ",
    )
    rr = RepairRound(
        round_number=1,
        failed_criteria_ids=["c1"],
        fixes_applied=["Updated sum row"],
        rechecked_ids=["c1"],
        verdict=v2,
        cost_usd=Decimal("0.010"),
    )
    run = VerificationRun(
        task_id=criteria.task_id,
        criteria=criteria,
        verdict=v2,
        rounds=[rr],
        total_cost_usd=Decimal("0.0125"),
    )

    payload = run.model_dump_json()
    restored = VerificationRun.model_validate_json(payload)
    assert restored == run
    assert v1.overall == CheckOutcome.fail
    assert restored.criteria.items[0].locked is True
    assert str(CheckOutcome.uncertain) == "uncertain"
    assert CheckerRisk.high.value == "high"
    assert DisagreementAction.ask_user.value == "ask_user"


def test_verification_contract_rejects_invalid_bounds_and_floats() -> None:
    """Validation rejects float Money, negative weight/confidence, and repair > 2."""
    with pytest.raises(ValidationError):
        CriteriaItem(id="c1", text="x", checker="ck", weight=-0.1)

    with pytest.raises(ValidationError):
        CheckResult(
            criterion_id="c1",
            checker="ck",
            outcome=CheckOutcome.pass_,
            reason="ok",
            cost_usd=0.5,  # type: ignore[arg-type]
        )

    with pytest.raises(ValidationError):
        CheckResult(
            criterion_id="c1",
            checker="ck",
            outcome=CheckOutcome.uncertain,
            reason="unsure",
            confidence=1.5,
        )

    with pytest.raises(ValidationError):
        RepairRound(
            round_number=3,
            verdict=Verdict(overall=CheckOutcome.fail),
        )
