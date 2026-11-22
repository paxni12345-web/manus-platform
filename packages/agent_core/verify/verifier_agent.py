"""Blind verifier agent isolated from CoT, chat transcripts, and agent claims.

Callers: Repair loop, runtime verification step, unit tests.
Constraints: BlindVerificationInput uses extra="forbid" and accepts only task_id,
user_prompt, criteria, deliverables, and evidence_refs.
"""

from __future__ import annotations

from collections.abc import Set as AbstractSet
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from packages.agent_core.verify.checker_registry import CheckerRegistry
from packages.agent_core.verify.evidence_collector import EvidenceCollector
from packages.agent_core.verify.judge_panel import JudgePanel
from packages.agent_core.verify.verdict import aggregate_verdict
from packages.contracts.verify import (
    AcceptanceCriteria,
    CheckOutcome,
    CheckResult,
    CriteriaItem,
    EvidenceRef,
    Verdict,
)


class BlindVerificationInput(BaseModel):
    """Strictly isolated verification input without CoT, transcripts, or claims."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    task_id: str = Field(min_length=1, max_length=128)
    user_prompt: str = Field(min_length=1, max_length=16000)
    criteria: AcceptanceCriteria
    deliverables: list[str] = Field(default_factory=list)
    evidence_refs: list[EvidenceRef] = Field(default_factory=list)


class BlindVerifier:
    """Evaluates AcceptanceCriteria solely from checkers, panel, and evidence."""

    def __init__(
        self,
        registry: CheckerRegistry,
        *,
        judge_panel: JudgePanel | None = None,
        require_evidence: bool = True,
    ) -> None:
        self._registry = registry
        self._judge_panel = judge_panel
        self._require_evidence = require_evidence

    async def verify(
        self,
        verification_input: BlindVerificationInput,
        *,
        workspace_root: Path | None = None,
        criterion_ids: AbstractSet[str] | None = None,
    ) -> Verdict:
        """Verify criteria blindly and return an aggregated Verdict."""
        results: list[CheckResult] = []
        target_items = [
            item
            for item in verification_input.criteria.items
            if criterion_ids is None or item.id in criterion_ids
        ]

        for item in target_items:
            result = await self._evaluate_item(
                item,
                verification_input,
                workspace_root=workspace_root,
            )
            results.append(result)

        subset_criteria = verification_input.criteria.model_copy(
            update={"items": target_items}
        )
        return aggregate_verdict(results, subset_criteria)

    async def _evaluate_item(
        self,
        item: CriteriaItem,
        verification_input: BlindVerificationInput,
        *,
        workspace_root: Path | None,
    ) -> CheckResult:
        """Evaluate a single criterion using registered checker or blind panel."""
        if self._require_evidence:
            insufficient = EvidenceCollector.evaluate_sufficiency(
                item, verification_input.evidence_refs
            )
            if insufficient is not None:
                return insufficient

        checker = self._registry.get_optional(item.checker)
        if checker is not None:
            return await checker.check(
                item,
                verification_input.evidence_refs,
                workspace_root=workspace_root,
            )

        if item.checker == "llm_judge" and self._judge_panel is not None:
            panel_result = await self._judge_panel.evaluate(
                item,
                verification_input.evidence_refs,
                verification_input.user_prompt,
            )
            reasons = "; ".join(v.reason for v in panel_result.votes) or "Panel vote"
            return CheckResult(
                criterion_id=item.id,
                checker=item.checker,
                outcome=panel_result.outcome,
                reason=reasons[:4000],
                evidence_refs=list(verification_input.evidence_refs),
                cost_usd=panel_result.total_cost_usd,
            )

        return CheckResult(
            criterion_id=item.id,
            checker=item.checker,
            outcome=CheckOutcome.uncertain,
            reason=f"No registered checker or judge for {item.checker!r}",
            confidence=0.0,
        )


__all__ = ["BlindVerificationInput", "BlindVerifier"]
