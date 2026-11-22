"""Bounded repair loop runner capped strictly at max_rounds <= 2.

Callers: Runtime verification orchestrator, unit tests.
Constraints: Targets only failed/uncertain criteria, re-checks only changed items,
never exceeds max_rounds <= 2, and reports remaining failures honestly.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path
from typing import Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

from packages.agent_core.verify.verdict import aggregate_verdict
from packages.agent_core.verify.verifier_agent import (
    BlindVerificationInput,
    BlindVerifier,
)
from packages.contracts.common import Money
from packages.contracts.verify import (
    CheckOutcome,
    CheckResult,
    CriteriaItem,
    RepairRound,
    Verdict,
)

MAX_REPAIR_ROUNDS_CAP: int = 2


class RepairAttempt(BaseModel):
    """Result of a single repair attempt produced by a RepairHandler."""

    model_config = ConfigDict(frozen=True)

    fixes_applied: list[str] = Field(default_factory=list)
    changed_criteria_ids: list[str] = Field(default_factory=list)
    updated_input: BlindVerificationInput
    cost_usd: Money = Decimal("0")


class RepairLoopResult(BaseModel):
    """Complete output of running the bounded verification-repair loop."""

    model_config = ConfigDict(frozen=True)

    final_verdict: Verdict
    rounds: list[RepairRound] = Field(default_factory=list)
    total_cost_usd: Money = Decimal("0")
    exhausted_rounds: bool = False


@runtime_checkable
class RepairHandler(Protocol):
    """Callback interface that attempts to fix failed/uncertain criteria."""

    async def repair(
        self,
        failed_criteria: Sequence[CriteriaItem],
        verdict: Verdict,
        round_number: int,
    ) -> RepairAttempt:
        """Apply targeted repairs and return updated BlindVerificationInput."""
        ...


class RepairLoopRunner:
    """Runs bounded verification + targeted repair rounds (strictly <= 2 rounds)."""

    def __init__(
        self,
        verifier: BlindVerifier,
        *,
        max_rounds: int = MAX_REPAIR_ROUNDS_CAP,
    ) -> None:
        if max_rounds < 1 or max_rounds > MAX_REPAIR_ROUNDS_CAP:
            raise ValueError(
                f"max_rounds must be between 1 and {MAX_REPAIR_ROUNDS_CAP}, "
                f"got {max_rounds}"
            )
        self._verifier = verifier
        self._max_rounds = max_rounds

    @property
    def max_rounds(self) -> int:
        """Configured maximum repair rounds (<= 2)."""
        return self._max_rounds

    async def run(
        self,
        initial_input: BlindVerificationInput,
        repair_handler: RepairHandler,
        *,
        workspace_root: Path | None = None,
    ) -> RepairLoopResult:
        """Run initial verification and up to max_rounds targeted repair cycles."""
        current_input = initial_input
        current_verdict = await self._verifier.verify(
            current_input,
            workspace_root=workspace_root,
        )
        results_by_id: dict[str, CheckResult] = {
            r.criterion_id: r for r in current_verdict.per_item
        }
        rounds: list[RepairRound] = []
        total_cost = sum((r.cost_usd for r in current_verdict.per_item), Decimal("0"))

        if current_verdict.overall == CheckOutcome.pass_:
            return RepairLoopResult(
                final_verdict=current_verdict,
                rounds=rounds,
                total_cost_usd=total_cost,
                exhausted_rounds=False,
            )

        for round_num in range(1, self._max_rounds + 1):
            failing_ids = [
                r.criterion_id
                for r in current_verdict.per_item
                if r.outcome != CheckOutcome.pass_
            ]
            if not failing_ids:
                break

            failing_id_set = set(failing_ids)
            failed_items = [
                item
                for item in current_input.criteria.items
                if item.id in failing_id_set
            ]

            attempt = await repair_handler.repair(
                failed_items, current_verdict, round_num
            )
            current_input = attempt.updated_input
            total_cost += attempt.cost_usd

            recheck_ids = [
                cid for cid in attempt.changed_criteria_ids if cid in failing_id_set
            ]
            if not recheck_ids:
                recheck_ids = list(failing_ids)

            recheck_verdict = await self._verifier.verify(
                current_input,
                workspace_root=workspace_root,
                criterion_ids=set(recheck_ids),
            )
            for res in recheck_verdict.per_item:
                results_by_id[res.criterion_id] = res
                total_cost += res.cost_usd

            current_verdict = aggregate_verdict(
                list(results_by_id.values()),
                current_input.criteria,
            )

            rounds.append(
                RepairRound(
                    round_number=round_num,
                    failed_criteria_ids=failing_ids,
                    fixes_applied=list(attempt.fixes_applied),
                    rechecked_ids=recheck_ids,
                    verdict=current_verdict,
                    cost_usd=attempt.cost_usd,
                )
            )

            if current_verdict.overall == CheckOutcome.pass_:
                return RepairLoopResult(
                    final_verdict=current_verdict,
                    rounds=rounds,
                    total_cost_usd=total_cost,
                    exhausted_rounds=False,
                )

        exhausted = current_verdict.overall != CheckOutcome.pass_
        return RepairLoopResult(
            final_verdict=current_verdict,
            rounds=rounds,
            total_cost_usd=total_cost,
            exhausted_rounds=exhausted,
        )


__all__ = [
    "MAX_REPAIR_ROUNDS_CAP",
    "RepairAttempt",
    "RepairHandler",
    "RepairLoopResult",
    "RepairLoopRunner",
]
