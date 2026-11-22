"""Unit tests for report_builder and telemetry."""

from __future__ import annotations

from decimal import Decimal

from packages.agent_core.verify.confidence_calibration import CalibrationMetrics
from packages.agent_core.verify.report_builder import build_verification_report
from packages.agent_core.verify.telemetry import VerifyTelemetryRecorder
from packages.contracts.verify import (
    AcceptanceCriteria,
    CheckOutcome,
    CheckResult,
    CriteriaItem,
    RepairRound,
    Verdict,
    VerificationRun,
)


def _make_verdict() -> Verdict:
    return Verdict(
        overall=CheckOutcome.fail,
        per_item=[
            CheckResult(
                criterion_id="c1",
                checker="numeric_recompute",
                outcome=CheckOutcome.pass_,
                reason="Sum matches.",
            ),
            CheckResult(
                criterion_id="c2",
                checker="claim_verifier",
                outcome=CheckOutcome.fail,
                reason="Missing citation.",
            ),
            CheckResult(
                criterion_id="c3",
                checker="honesty_check",
                outcome=CheckOutcome.uncertain,
                reason="No tool log.",
            ),
        ],
        suggested_fixes=["Add citation for c2."],
    )


def test_report_builder_thai_and_english_honest_counts() -> None:
    verdict = _make_verdict()
    cal = CalibrationMetrics(
        sample_count=10,
        ece=0.05,
        bins=[],
        recommended_uncertain_threshold=0.8,
    )
    th_report = build_verification_report(verdict, language="th", calibration=cal)
    assert "ตรวจ 3 ข้อ ผ่าน 1 ข้อ ไม่ผ่าน 1 ข้อ ไม่แน่ใจ 1 ข้อ" in th_report
    assert "c2" in th_report
    assert "c3" in th_report

    en_report = build_verification_report(verdict, language="en")
    assert "Checked 3 item(s): 1 passed, 1 failed, 1 uncertain" in en_report
    assert "Suggested fixes:" in en_report


def test_telemetry_recorder_metrics() -> None:
    recorder = VerifyTelemetryRecorder()
    criteria = AcceptanceCriteria(
        task_id="t1",
        items=[CriteriaItem(id="c1", text="check", checker="numeric_recompute")],
    )
    pass_verdict = Verdict(
        overall=CheckOutcome.pass_,
        per_item=[
            CheckResult(
                criterion_id="c1",
                checker="numeric_recompute",
                outcome=CheckOutcome.pass_,
                reason="ok",
            )
        ],
    )
    fail_verdict = Verdict(overall=CheckOutcome.fail)

    recorder.record_run(
        VerificationRun(
            task_id="t1",
            criteria=criteria,
            verdict=pass_verdict,
            total_cost_usd=Decimal("0.02"),
        ),
        human_approved=True,
    )
    recorder.record_run(
        VerificationRun(
            task_id="t2",
            criteria=criteria,
            verdict=pass_verdict,
            rounds=[
                RepairRound(
                    round_number=1,
                    failed_criteria_ids=["c1"],
                    fixes_applied=["fixed"],
                    rechecked_ids=["c1"],
                    verdict=pass_verdict,
                    cost_usd=Decimal("0.03"),
                )
            ],
            total_cost_usd=Decimal("0.05"),
        ),
        human_approved=False,
    )
    recorder.record_run(
        VerificationRun(
            task_id="t3",
            criteria=criteria,
            verdict=fail_verdict,
            total_cost_usd=Decimal("0.01"),
        ),
        human_approved=True,
    )

    summary = recorder.summary()
    assert summary.total_runs == 3
    assert summary.first_pass_rate == round(1 / 3, 6)
    assert summary.avg_repair_rounds == round(1 / 3, 6)
    assert summary.total_cost_usd == Decimal("0.08")
    assert summary.false_pass_count == 1
    assert summary.false_fail_count == 1
