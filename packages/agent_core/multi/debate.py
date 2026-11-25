"""Policy-gated structured debate (proponent, opponent, judge) within budget."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class DebateTurn:
    """Single argument turn in a structured debate."""

    speaker: str
    argument: str
    cost_usd: Decimal


@dataclass(frozen=True, slots=True)
class DebateResult:
    """Outcome of a policy-gated debate."""

    used_debate: bool
    decision: str
    rationale: str
    total_cost_usd: Decimal
    turns: list[DebateTurn] = field(default_factory=list)


class DebateCoordinator:
    """Runs proponent/opponent/judge debate only for hard policy-approved tasks."""

    def __init__(self, *, policy_allows: bool = True, max_rounds: int = 2) -> None:
        self.policy_allows = policy_allows
        self.max_rounds = max_rounds

    async def run(
        self,
        *,
        question: str,
        is_hard_decision: bool,
        budget_usd: Decimal,
        proponent: Callable[[str, int], Awaitable[DebateTurn]],
        opponent: Callable[[str, int], Awaitable[DebateTurn]],
        judge: Callable[[str, list[DebateTurn]], Awaitable[tuple[str, str, Decimal]]],
    ) -> DebateResult:
        """Execute debate if allowed and hard, stopping when budget is reached."""
        if not self.policy_allows or not is_hard_decision:
            return DebateResult(
                used_debate=False,
                decision="skipped",
                rationale="Debate skipped: policy disallowed or decision is trivial.",
                total_cost_usd=Decimal("0"),
            )

        turns: list[DebateTurn] = []
        spent = Decimal("0")

        for round_idx in range(1, self.max_rounds + 1):
            pro_turn = await proponent(question, round_idx)
            if spent + pro_turn.cost_usd > budget_usd:
                break
            turns.append(pro_turn)
            spent += pro_turn.cost_usd

            opp_turn = await opponent(question, round_idx)
            if spent + opp_turn.cost_usd > budget_usd:
                break
            turns.append(opp_turn)
            spent += opp_turn.cost_usd

        decision, rationale, judge_cost = await judge(question, turns)
        spent += judge_cost
        return DebateResult(
            used_debate=True,
            decision=decision,
            rationale=rationale,
            total_cost_usd=spent,
            turns=turns,
        )


__all__ = ["DebateCoordinator", "DebateResult", "DebateTurn"]
