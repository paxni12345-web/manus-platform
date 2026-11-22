"""Unit tests for DisagreementResolver handling split multi-judge votes."""

from __future__ import annotations

from packages.agent_core.verify.disagreement import DisagreementResolver
from packages.agent_core.verify.judge_panel import JudgeVote
from packages.contracts.verify import (
    CheckOutcome,
    CriteriaItem,
    DisagreementAction,
)


def _split_votes(
    *, reason_a: str = "looks good", reason_b: str = "fails check"
) -> list[JudgeVote]:
    return [
        JudgeVote(judge_id="j1", outcome=CheckOutcome.pass_, reason=reason_a),
        JudgeVote(judge_id="j2", outcome=CheckOutcome.fail, reason=reason_b),
    ]


def test_resolver_never_picks_winning_side_and_requests_evidence_when_missing() -> None:
    resolver = DisagreementResolver()
    crit = CriteriaItem(id="c1", text="Accuracy", checker="llm_judge")

    res = resolver.resolve(crit, _split_votes(), evidence_count=0)
    assert res.outcome == CheckOutcome.uncertain
    assert res.action == DisagreementAction.request_evidence


def test_resolver_adds_judge_when_tiebreaker_available_in_round_one() -> None:
    resolver = DisagreementResolver()
    crit = CriteriaItem(id="c1", text="Accuracy", checker="llm_judge")

    res = resolver.resolve(
        crit,
        _split_votes(),
        available_extra_judges=1,
        evidence_count=2,
        round_number=1,
    )
    assert res.outcome == CheckOutcome.uncertain
    assert res.action == DisagreementAction.add_judge


def test_resolver_asks_user_when_no_extra_judges_or_later_round() -> None:
    resolver = DisagreementResolver()
    crit = CriteriaItem(id="c1", text="Accuracy", checker="llm_judge")

    res = resolver.resolve(
        crit,
        _split_votes(),
        available_extra_judges=0,
        evidence_count=2,
        round_number=2,
    )
    assert res.outcome == CheckOutcome.uncertain
    assert res.action == DisagreementAction.ask_user
