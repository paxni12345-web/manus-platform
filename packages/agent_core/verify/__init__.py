"""VerificationService orchestrating blind verification, repair, honesty, and gates.

Callers: Task completion hooks (gated behind FeatureFlags.ext2_verify), API/tests.
Constraints: Strictly isolated from agent_core execution loop, planner, and apps.
"""

from __future__ import annotations

from collections.abc import Sequence
from collections.abc import Set as AbstractSet
from decimal import Decimal
from pathlib import Path
from typing import Literal

from packages.agent_core.verify.budget import VerificationBudgetPolicy
from packages.agent_core.verify.checker_registry import CheckerRegistry
from packages.agent_core.verify.criteria import CriteriaManager
from packages.agent_core.verify.criteria_generator import CriteriaGenerator
from packages.agent_core.verify.finish_gate import FinishGate, FinishGateDecision
from packages.agent_core.verify.honesty_check import ExecutionEvidence, check_honesty
from packages.agent_core.verify.policy import VerificationPolicy
from packages.agent_core.verify.repair_loop import RepairHandler, RepairLoopRunner
from packages.agent_core.verify.telemetry import VerifyTelemetryRecorder
from packages.agent_core.verify.verifier_agent import (
    BlindVerificationInput,
    BlindVerifier,
)
from packages.config.feature_flags import FeatureFlags
from packages.contracts.tool import FinishValidation
from packages.contracts.verify import (
    AcceptanceCriteria,
    CheckOutcome,
    EvidenceRef,
    Verdict,
    VerificationRun,
)


class VerificationService:
    """Facade coordinating criteria generation, blind verification, and finish gates."""

    def __init__(
        self,
        *,
        flags: FeatureFlags | None = None,
        registry: CheckerRegistry | None = None,
        verifier: BlindVerifier | None = None,
        criteria_generator: CriteriaGenerator | None = None,
        policy: VerificationPolicy | None = None,
        budget_policy: VerificationBudgetPolicy | None = None,
        telemetry: VerifyTelemetryRecorder | None = None,
        finish_gate: FinishGate | None = None,
        max_repair_rounds: int = 2,
    ) -> None:
        self._flags = flags or FeatureFlags()
        self._registry = registry or CheckerRegistry()
        self._verifier = verifier or BlindVerifier(self._registry)
        self._generator = criteria_generator or CriteriaGenerator()
        self._policy = policy or VerificationPolicy()
        self._budget_policy = budget_policy or VerificationBudgetPolicy()
        self._telemetry = telemetry or VerifyTelemetryRecorder()
        self._finish_gate = finish_gate or FinishGate()
        self._repair_runner = RepairLoopRunner(
            self._verifier, max_rounds=max_repair_rounds
        )

    @property
    def telemetry(self) -> VerifyTelemetryRecorder:
        """Return the telemetry recorder used by this verification service."""
        return self._telemetry

    def generate_criteria(
        self,
        task_id: str,
        user_prompt: str,
        *,
        task_type: str | None = None,
        attached_files: Sequence[str] = (),
    ) -> AcceptanceCriteria:
        """Generate code-first AcceptanceCriteria for a task."""
        return self._generator.generate(
            task_id,
            user_prompt,
            task_type=task_type,
            attached_files=attached_files,
        )

    async def verify_and_repair(
        self,
        *,
        task_id: str,
        user_prompt: str,
        criteria: AcceptanceCriteria,
        deliverables: Sequence[str],
        evidence_refs: Sequence[EvidenceRef],
        finish_validation: FinishValidation,
        repair_handler: RepairHandler | None = None,
        draft_report: str = "",
        execution_evidence: Sequence[ExecutionEvidence] = (),
        action_types: AbstractSet[str] = frozenset(),
        org_policy_required: bool = False,
        task_cap_usd: Decimal | None = None,
        workspace_root: Path | None = None,
        language: Literal["th", "en"] = "th",
    ) -> tuple[VerificationRun, FinishGateDecision]:
        """Run blind verification, bounded repair, honesty check, and finish gate."""
        if not self._flags.is_enabled("ext2_verify"):
            skipped_verdict = Verdict(
                overall=CheckOutcome.uncertain,
                summary="Verification skipped: FeatureFlags.ext2_verify is False.",
            )
            run = VerificationRun(
                task_id=task_id, criteria=criteria, verdict=skipped_verdict
            )
            gate = self._finish_gate.evaluate(
                self._flags, finish_validation, criteria, None, language=language
            )
            return run, gate

        if task_cap_usd is not None:
            self._budget_policy.allocate(self._registry.list_metas(), task_cap_usd)

        blind_input = BlindVerificationInput(
            task_id=task_id,
            user_prompt=user_prompt,
            criteria=criteria,
            deliverables=list(deliverables),
            evidence_refs=list(evidence_refs),
        )
        rounds = []
        if repair_handler is not None:
            loop_res = await self._repair_runner.run(
                blind_input, repair_handler, workspace_root=workspace_root
            )
            verdict = loop_res.final_verdict
            rounds = loop_res.rounds
            total_cost = loop_res.total_cost_usd
        else:
            verdict = await self._verifier.verify(
                blind_input, workspace_root=workspace_root
            )
            total_cost = sum((r.cost_usd for r in verdict.per_item), Decimal("0"))

        if draft_report.strip():
            _, honesty_res = check_honesty(draft_report, execution_evidence)
            if honesty_res.outcome != CheckOutcome.pass_:
                verdict = verdict.model_copy(
                    update={
                        "overall": CheckOutcome.fail,
                        "per_item": [*verdict.per_item, honesty_res],
                    }
                )

        run = VerificationRun(
            task_id=task_id,
            criteria=criteria,
            verdict=verdict,
            rounds=rounds,
            total_cost_usd=total_cost,
        )
        self._telemetry.record_run(run)

        policy_decision = self._policy.enforce(
            verdict,
            action_types=action_types,
            org_policy_required=org_policy_required,
            allow_bypass=False,
        )
        gate = self._finish_gate.evaluate(
            self._flags,
            finish_validation,
            criteria,
            verdict,
            repair_rounds_used=len(rounds),
            max_repair_rounds=self._repair_runner.max_rounds,
            language=language,
        )
        if not policy_decision.allowed and gate.allowed:
            gate = gate.model_copy(
                update={
                    "allowed": False,
                    "summary": f"{policy_decision.reason}\n{gate.summary}",
                }
            )
        return run, gate


__all__ = [
    "BlindVerificationInput",
    "BlindVerifier",
    "CheckerRegistry",
    "CriteriaGenerator",
    "CriteriaManager",
    "FinishGate",
    "FinishGateDecision",
    "VerificationBudgetPolicy",
    "VerificationPolicy",
    "VerificationService",
    "VerifyTelemetryRecorder",
]
