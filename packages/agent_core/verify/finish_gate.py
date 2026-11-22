"""FinishGate integrating FeatureFlags.ext2_verify and FinishValidation.

Callers: Finish tool integration, verification orchestrator.
Constraints: Allowed imports only (contracts, config, verify.*); no runtime/DB.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from packages.agent_core.verify.report_builder import build_verification_report
from packages.config.feature_flags import FeatureFlags
from packages.contracts.tool import FinishValidation
from packages.contracts.verify import AcceptanceCriteria, CheckOutcome, Verdict


class FinishGateDecision(BaseModel):
    """Decision returned by FinishGate.evaluate."""

    model_config = ConfigDict(frozen=True)

    allowed: bool
    bypassed: bool
    budget_exhausted: bool = False
    finish_validation: FinishValidation
    verdict: Verdict | None = None
    blocking_criteria_ids: list[str] = Field(default_factory=list)
    summary: str = ""


class FinishGate:
    """Gate task completion on required criteria when ext2_verify is enabled."""

    def evaluate(
        self,
        flags: FeatureFlags,
        finish_validation: FinishValidation,
        criteria: AcceptanceCriteria | None = None,
        verdict: Verdict | None = None,
        *,
        repair_rounds_used: int = 0,
        max_repair_rounds: int = 2,
        language: Literal["th", "en"] = "en",
    ) -> FinishGateDecision:
        """Evaluate whether the task is allowed to finish."""
        if not flags.is_enabled("ext2_verify"):
            return FinishGateDecision(
                allowed=finish_validation.ok,
                bypassed=True,
                finish_validation=finish_validation,
                verdict=verdict,
                summary="Verification bypassed (ext2_verify=False).",
            )

        if not finish_validation.ok:
            return FinishGateDecision(
                allowed=False,
                bypassed=False,
                finish_validation=finish_validation,
                verdict=verdict,
                summary="Finish blocked: deliverable validation failed.",
            )

        required_ids = (
            [item.id for item in criteria.items if item.required]
            if criteria is not None
            else []
        )
        if verdict is None:
            if required_ids:
                return FinishGateDecision(
                    allowed=False,
                    bypassed=False,
                    finish_validation=finish_validation,
                    verdict=None,
                    blocking_criteria_ids=required_ids,
                    summary=(
                        "Finish blocked: verification verdict is missing for "
                        f"{len(required_ids)} required criterion(ia)."
                    ),
                )
            return FinishGateDecision(
                allowed=True,
                bypassed=False,
                finish_validation=finish_validation,
                verdict=None,
                summary="Finish allowed: no required verification criteria.",
            )

        outcome_by_id = {res.criterion_id: res.outcome for res in verdict.per_item}
        blocking: list[str] = []
        for req_id in required_ids:
            if outcome_by_id.get(req_id) != CheckOutcome.pass_:
                blocking.append(req_id)

        if not required_ids and verdict.overall != CheckOutcome.pass_:
            blocking = [
                res.criterion_id
                for res in verdict.per_item
                if res.outcome != CheckOutcome.pass_
            ]

        report = build_verification_report(verdict, language=language)
        if not blocking and verdict.overall == CheckOutcome.pass_:
            return FinishGateDecision(
                allowed=True,
                bypassed=False,
                finish_validation=finish_validation,
                verdict=verdict,
                summary=report,
            )

        if not blocking:
            return FinishGateDecision(
                allowed=True,
                bypassed=False,
                finish_validation=finish_validation,
                verdict=verdict,
                summary=report,
            )

        if repair_rounds_used >= max_repair_rounds:
            honest_prefix = (
                f"Repair budget exhausted ({repair_rounds_used}/{max_repair_rounds}); "
                f"unresolved required criteria: {', '.join(blocking)}."
            )
            return FinishGateDecision(
                allowed=True,
                bypassed=False,
                budget_exhausted=True,
                finish_validation=finish_validation,
                verdict=verdict,
                blocking_criteria_ids=blocking,
                summary=f"{honest_prefix}\n{report}",
            )

        return FinishGateDecision(
            allowed=False,
            bypassed=False,
            finish_validation=finish_validation,
            verdict=verdict,
            blocking_criteria_ids=blocking,
            summary=(
                f"Finish blocked by required criteria: {', '.join(blocking)}.\n{report}"
            ),
        )


__all__ = ["FinishGate", "FinishGateDecision"]
