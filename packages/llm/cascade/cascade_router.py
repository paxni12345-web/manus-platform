"""Cascade router: start cheap -> check quality gate -> escalate if needed.

Callers: LLM client, agent runtime, and unit tests.
Constraints: Respects step_kind (plan/act/summarize/extract), difficulty, and budget.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from packages.contracts.llm import LLMRequest, LLMResponse
from packages.llm.cascade.budget_aware import BudgetAwareSelector, ModelTierOption
from packages.llm.cascade.difficulty_estimator import (
    DifficultyEstimator,
    DifficultyLevel,
)
from packages.llm.cascade.quality_gate import QualityGate, QualityGateConfig
from packages.llm.errors import LLMError


class CascadeStepKind(StrEnum):
    """Agent step classification guiding initial model tier selection."""

    plan = "plan"
    act = "act"
    summarize = "summarize"
    extract = "extract"


@dataclass(frozen=True, slots=True)
class CascadeDecision:
    """Final response and cascade execution trace."""

    response: LLMResponse
    selected_model: str
    attempts: tuple[str, ...]
    escalated: bool
    budget_warning: str | None


class CascadeRouter:
    """Executes cheap-first model cascade with quality gate and budget awareness."""

    def __init__(
        self,
        tiers: Sequence[ModelTierOption],
        *,
        estimator: DifficultyEstimator | None = None,
        quality_gate: QualityGate | None = None,
        budget_selector: BudgetAwareSelector | None = None,
    ) -> None:
        if not tiers:
            raise ValueError("CascadeRouter requires at least one ModelTierOption")
        self._tiers = sorted(tiers, key=lambda t: t.tier_rank)
        self._estimator = estimator or DifficultyEstimator()
        self._gate = quality_gate or QualityGate()
        self._budget = budget_selector or BudgetAwareSelector()

    def _starting_index(
        self,
        level: DifficultyLevel,
        step_kind: CascadeStepKind,
    ) -> int:
        if len(self._tiers) == 1:
            return 0
        if step_kind in {CascadeStepKind.summarize, CascadeStepKind.extract}:
            return 0
        if level == DifficultyLevel.critical:
            return len(self._tiers) - 1
        if level == DifficultyLevel.high and step_kind == CascadeStepKind.plan:
            return min(1, len(self._tiers) - 1)
        return 0

    async def execute(
        self,
        request: LLMRequest,
        invoke_fn: Callable[[LLMRequest], Awaitable[LLMResponse]],
        *,
        step_kind: CascadeStepKind = CascadeStepKind.act,
        prior_failures: int = 0,
        remaining_budget_usd: Decimal | None = None,
        gate_config: QualityGateConfig | None = None,
    ) -> CascadeDecision:
        """Run cascade starting at estimated tier and escalating on gate failure."""
        est = self._estimator.estimate(
            request, step_kind=step_kind.value, prior_failures=prior_failures
        )
        start_idx = self._starting_index(est.level, step_kind)
        preferred = self._tiers[start_idx]

        adj = self._budget.select(
            request,
            preferred,
            self._tiers,
            remaining_budget_usd=remaining_budget_usd,
        )
        if adj.downgraded:
            active_tiers = [adj.selected]
        else:
            start_pos = next(
                (
                    i
                    for i, t in enumerate(self._tiers)
                    if t.model_id == adj.selected.model_id
                ),
                0,
            )
            active_tiers = self._tiers[start_pos:]

        attempts: list[str] = []
        last_response: LLMResponse | None = None
        last_error: LLMError | None = None

        for idx, tier in enumerate(active_tiers):
            attempts.append(tier.model_id)
            tiered_req = request.model_copy(update={"model": tier.model_id})
            try:
                resp = await invoke_fn(tiered_req)
            except LLMError as exc:
                last_error = exc
                if idx == len(active_tiers) - 1:
                    raise
                continue

            last_response = resp
            gate_res = self._gate.evaluate(
                tiered_req, resp, override_config=gate_config
            )
            if gate_res.passed or idx == len(active_tiers) - 1:
                return CascadeDecision(
                    response=resp,
                    selected_model=tier.model_id,
                    attempts=tuple(attempts),
                    escalated=len(attempts) > 1,
                    budget_warning=adj.warning,
                )

        if last_response is not None:
            return CascadeDecision(
                response=last_response,
                selected_model=attempts[-1],
                attempts=tuple(attempts),
                escalated=len(attempts) > 1,
                budget_warning=adj.warning,
            )
        if last_error is not None:
            raise last_error
        raise RuntimeError("CascadeRouter exhausted tiers without response")


__all__ = ["CascadeDecision", "CascadeRouter", "CascadeStepKind"]
