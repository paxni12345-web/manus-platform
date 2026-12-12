"""Unit tests for finish_gate."""

from __future__ import annotations

import asyncio

from packages.agent_core.verify import VerificationService
from packages.agent_core.verify.finish_gate import FinishGate
from packages.config.feature_flags import FeatureFlags
from packages.contracts.tool import FinishValidation
from packages.contracts.verify import (
    AcceptanceCriteria,
    CheckOutcome,
    CheckResult,
    CriteriaItem,
    Verdict,
)


def _criteria() -> AcceptanceCriteria:
    return AcceptanceCriteria(
        task_id="t1",
        items=[
            CriteriaItem(id="req1", text="Required check", checker="c1", required=True),
            CriteriaItem(
                id="opt1", text="Optional check", checker="c2", required=False
            ),
        ],
    )


def test_finish_gate_bypasses_when_flag_disabled() -> None:
    gate = FinishGate()
    flags = FeatureFlags()  # ext2_verify defaults to False
    assert flags.ext2_verify is False
    decision = gate.evaluate(
        flags,
        FinishValidation(ok=True),
        criteria=_criteria(),
        verdict=None,
    )
    assert decision.bypassed is True
    assert decision.allowed is True


def test_finish_gate_blocks_required_failure_then_allows_when_budget_exhausted() -> (
    None
):
    gate = FinishGate()
    flags = FeatureFlags(ext2_verify=True)
    verdict = Verdict(
        overall=CheckOutcome.fail,
        per_item=[
            CheckResult(
                criterion_id="req1",
                checker="c1",
                outcome=CheckOutcome.fail,
                reason="Missing data.",
            ),
            CheckResult(
                criterion_id="opt1",
                checker="c2",
                outcome=CheckOutcome.pass_,
                reason="OK.",
            ),
        ],
    )

    blocked = gate.evaluate(
        flags,
        FinishValidation(ok=True),
        criteria=_criteria(),
        verdict=verdict,
        repair_rounds_used=0,
        max_repair_rounds=2,
    )
    assert blocked.allowed is False
    assert blocked.bypassed is False
    assert blocked.blocking_criteria_ids == ["req1"]

    exhausted = gate.evaluate(
        flags,
        FinishValidation(ok=True),
        criteria=_criteria(),
        verdict=verdict,
        repair_rounds_used=2,
        max_repair_rounds=2,
    )
    assert exhausted.allowed is True
    assert exhausted.budget_exhausted is True
    assert "Repair budget exhausted" in exhausted.summary


def test_finish_gate_allows_when_all_required_pass() -> None:
    gate = FinishGate()
    flags = FeatureFlags(ext2_verify=True)
    verdict = Verdict(
        overall=CheckOutcome.uncertain,
        per_item=[
            CheckResult(
                criterion_id="req1",
                checker="c1",
                outcome=CheckOutcome.pass_,
                reason="Verified.",
            ),
            CheckResult(
                criterion_id="opt1",
                checker="c2",
                outcome=CheckOutcome.uncertain,
                reason="Optional uncertain.",
            ),
        ],
    )
    decision = gate.evaluate(
        flags,
        FinishValidation(ok=True),
        criteria=_criteria(),
        verdict=verdict,
    )
    assert decision.allowed is True
    assert decision.blocking_criteria_ids == []


def test_verification_service_respects_flag_and_honesty_policy() -> None:
    crit = AcceptanceCriteria(task_id="t1", items=[])
    off_svc = VerificationService()
    run_off, gate_off = asyncio.run(
        off_svc.verify_and_repair(
            task_id="t1",
            user_prompt="Summarize sales",
            criteria=crit,
            deliverables=[],
            evidence_refs=[],
            finish_validation=FinishValidation(ok=True),
        )
    )
    assert run_off.task_id == "t1"
    assert gate_off.bypassed is True
    assert gate_off.allowed is True

    on_svc = VerificationService(flags=FeatureFlags(ext2_verify=True))
    run_on, gate_on = asyncio.run(
        on_svc.verify_and_repair(
            task_id="t1",
            user_prompt="Summarize sales",
            criteria=crit,
            deliverables=[],
            evidence_refs=[],
            finish_validation=FinishValidation(ok=True),
            draft_report="All tests passed cleanly.",
            action_types={"external_send"},
        )
    )
    assert run_on.verdict.overall == CheckOutcome.fail
    assert gate_on.allowed is False
    assert on_svc.telemetry.summary().total_runs == 1


def test_agent_runtime_wires_finish_gate_when_ext2_verify_enabled() -> None:
    from packages.agent_core.runtime import AgentRuntime
    from packages.config.settings import DatabaseSettings, Settings

    db = DatabaseSettings(url="sqlite+aiosqlite:///:memory:")
    rt_off = AgentRuntime(
        settings=Settings(
            app_env="test", db=db, features=FeatureFlags(ext2_verify=False)
        )
    )
    assert rt_off.finish_gate is None
    assert rt_off.evaluate_finish_gate(FinishValidation(ok=True)).bypassed is True

    rt_on = AgentRuntime(
        settings=Settings(
            app_env="test", db=db, features=FeatureFlags(ext2_verify=True)
        )
    )
    assert isinstance(rt_on.finish_gate, FinishGate)
    dec = rt_on.evaluate_finish_gate(
        FinishValidation(ok=True), criteria=_criteria(), verdict=None
    )
    assert dec.bypassed is False
    assert dec.allowed is False
