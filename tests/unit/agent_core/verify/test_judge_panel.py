"""Unit tests for JudgePanel abstention, budget tracking, and split detection."""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal

import pytest

from packages.agent_core.verify.judge_panel import (
    BlindJudgePort,
    JudgePanel,
    JudgeVote,
)
from packages.contracts.verify import CheckOutcome, CriteriaItem, EvidenceRef


class _StubJudge:
    def __init__(
        self,
        judge_id: str,
        outcome: CheckOutcome,
        *,
        cost: Decimal = Decimal("0.01"),
        abstained: bool = False,
    ) -> None:
        self._id = judge_id
        self._outcome = outcome
        self._cost = cost
        self._abstained = abstained

    @property
    def judge_id(self) -> str:
        return self._id

    async def evaluate(
        self,
        criterion: CriteriaItem,
        evidence: Sequence[EvidenceRef],
        user_prompt: str,
    ) -> JudgeVote:
        return JudgeVote(
            judge_id=self._id,
            outcome=self._outcome,
            reason=f"{self._id} voted {self._outcome.value}",
            confidence=0.8,
            cost_usd=self._cost,
            abstained=self._abstained,
        )


def _criterion() -> CriteriaItem:
    return CriteriaItem(id="c1", text="Quality check", checker="llm_judge")


async def test_unanimous_pass_and_budget_tracking() -> None:
    j1 = _StubJudge("j1", CheckOutcome.pass_, cost=Decimal("0.02"))
    j2 = _StubJudge("j2", CheckOutcome.pass_, cost=Decimal("0.02"))
    assert isinstance(j1, BlindJudgePort)

    panel = JudgePanel([j1, j2], budget_cap_usd=Decimal("0.05"))
    res = await panel.evaluate(_criterion(), [], "Write summary")

    assert res.outcome == CheckOutcome.pass_
    assert res.has_disagreement is False
    assert res.total_cost_usd == Decimal("0.04")
    assert panel.spent_usd == Decimal("0.04")
    assert panel.remaining_budget_usd == Decimal("0.01")


async def test_split_votes_mark_disagreement_uncertain() -> None:
    panel = JudgePanel(
        [
            _StubJudge("j1", CheckOutcome.pass_),
            _StubJudge("j2", CheckOutcome.fail),
        ]
    )
    res = await panel.evaluate(_criterion(), [], "Check tone")
    assert res.has_disagreement is True
    assert res.outcome == CheckOutcome.uncertain


async def test_budget_exhaustion_causes_abstention() -> None:
    panel = JudgePanel(
        [
            _StubJudge("j1", CheckOutcome.pass_, cost=Decimal("0.03")),
            _StubJudge("j2", CheckOutcome.pass_, cost=Decimal("0.03")),
        ],
        budget_cap_usd=Decimal("0.03"),
    )
    res = await panel.evaluate(_criterion(), [], "Check tone")
    assert res.abstained_count == 1
    assert res.votes[1].abstained is True
    assert panel.spent_usd == Decimal("0.03")


def test_negative_budget_raises() -> None:
    with pytest.raises(ValueError, match="non-negative"):
        JudgePanel([], budget_cap_usd=Decimal("-0.01"))
