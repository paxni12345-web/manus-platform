"""Multi-judge blind panel with abstention, budget tracking, and split detection.

Callers: Blind verifier, disagreement resolver, unit tests.
Constraints: Split votes or total abstention yield CheckOutcome.uncertain.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from typing import Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.common import Money
from packages.contracts.verify import CheckOutcome, CriteriaItem, EvidenceRef


class JudgeVote(BaseModel):
    """Single blind judge evaluation vote for one criterion."""

    model_config = ConfigDict(frozen=True)

    judge_id: str = Field(min_length=1, max_length=128)
    outcome: CheckOutcome
    reason: str = Field(min_length=1, max_length=4000)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    cost_usd: Money = Decimal("0")
    abstained: bool = False


class PanelResult(BaseModel):
    """Aggregated outcome from a multi-judge panel evaluation."""

    model_config = ConfigDict(frozen=True)

    votes: list[JudgeVote] = Field(default_factory=list)
    outcome: CheckOutcome
    has_disagreement: bool = False
    total_cost_usd: Money = Decimal("0")
    abstained_count: int = Field(default=0, ge=0)


@runtime_checkable
class BlindJudgePort(Protocol):
    """Port interface for an independent blind LLM or rubric judge."""

    @property
    def judge_id(self) -> str:
        """Unique identifier for this judge."""
        ...

    async def evaluate(
        self,
        criterion: CriteriaItem,
        evidence: Sequence[EvidenceRef],
        user_prompt: str,
    ) -> JudgeVote:
        """Evaluate a criterion using only blind evidence and user prompt."""
        ...


class JudgePanel:
    """Runs multiple BlindJudgePort instances with abstention and budget tracking."""

    def __init__(
        self,
        judges: Sequence[BlindJudgePort],
        *,
        budget_cap_usd: Decimal | None = None,
    ) -> None:
        if budget_cap_usd is not None and budget_cap_usd < Decimal("0"):
            raise ValueError("budget_cap_usd must be non-negative")
        self._judges = list(judges)
        self._budget_cap_usd = budget_cap_usd
        self._spent_usd = Decimal("0")

    @property
    def spent_usd(self) -> Decimal:
        """Total USD spent across all panel evaluations."""
        return self._spent_usd

    @property
    def remaining_budget_usd(self) -> Decimal | None:
        """Remaining USD budget, or None if uncapped."""
        if self._budget_cap_usd is None:
            return None
        return max(Decimal("0"), self._budget_cap_usd - self._spent_usd)

    async def evaluate(
        self,
        criterion: CriteriaItem,
        evidence: Sequence[EvidenceRef],
        user_prompt: str,
    ) -> PanelResult:
        """Collect votes from judges while respecting budget and abstentions."""
        votes: list[JudgeVote] = []
        round_cost = Decimal("0")
        abstained_count = 0

        for judge in self._judges:
            if (
                self._budget_cap_usd is not None
                and self._spent_usd >= self._budget_cap_usd
            ):
                abstained_count += 1
                votes.append(
                    JudgeVote(
                        judge_id=judge.judge_id,
                        outcome=CheckOutcome.uncertain,
                        reason="Abstained: verification judge budget exhausted",
                        confidence=0.0,
                        cost_usd=Decimal("0"),
                        abstained=True,
                    )
                )
                continue

            vote = await judge.evaluate(criterion, evidence, user_prompt)
            self._spent_usd += vote.cost_usd
            round_cost += vote.cost_usd
            votes.append(vote)
            if vote.abstained or vote.outcome == CheckOutcome.uncertain:
                abstained_count += 1

        decisive = [
            v
            for v in votes
            if not v.abstained and v.outcome in (CheckOutcome.pass_, CheckOutcome.fail)
        ]
        pass_count = sum(1 for v in decisive if v.outcome == CheckOutcome.pass_)
        fail_count = sum(1 for v in decisive if v.outcome == CheckOutcome.fail)

        if not decisive:
            outcome = CheckOutcome.uncertain
            has_disagreement = False
        elif pass_count > 0 and fail_count > 0:
            outcome = CheckOutcome.uncertain
            has_disagreement = True
        elif pass_count > 0:
            outcome = CheckOutcome.pass_
            has_disagreement = False
        else:
            outcome = CheckOutcome.fail
            has_disagreement = False

        return PanelResult(
            votes=votes,
            outcome=outcome,
            has_disagreement=has_disagreement,
            total_cost_usd=round_cost,
            abstained_count=abstained_count,
        )


__all__ = ["BlindJudgePort", "JudgePanel", "JudgeVote", "PanelResult"]
