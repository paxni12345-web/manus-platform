"""Disagreement resolution for split multi-judge verification votes.

Callers: Blind verifier, repair loop, unit tests.
Constraints: Never silently picks a winning side when judges split.
"""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict, Field

from packages.agent_core.verify.judge_panel import JudgeVote
from packages.contracts.verify import (
    CheckOutcome,
    CriteriaItem,
    DisagreementAction,
)


class DisagreementResolution(BaseModel):
    """Explicit resolution plan produced when judges disagree."""

    model_config = ConfigDict(frozen=True)

    criterion_id: str = Field(min_length=1, max_length=128)
    action: DisagreementAction
    reason: str = Field(min_length=1, max_length=2000)
    votes: list[JudgeVote] = Field(default_factory=list)
    outcome: CheckOutcome = CheckOutcome.uncertain


class DisagreementResolver:
    """Resolves split judge votes into explicit DisagreementAction steps."""

    def resolve(
        self,
        criterion: CriteriaItem,
        votes: Sequence[JudgeVote],
        *,
        available_extra_judges: int = 0,
        evidence_count: int = 0,
        round_number: int = 1,
    ) -> DisagreementResolution:
        """Select an explicit DisagreementAction without silently picking a winner."""
        missing_evidence_cited = any(
            "missing" in v.reason.lower() or "insufficient" in v.reason.lower()
            for v in votes
        )

        if evidence_count <= 0 or missing_evidence_cited:
            action = DisagreementAction.request_evidence
            reason = (
                f"Split votes on {criterion.id!r} with insufficient evidence; "
                "requesting additional evidence."
            )
        elif available_extra_judges > 0 and round_number <= 1:
            action = DisagreementAction.add_judge
            reason = (
                f"Split votes on {criterion.id!r}; adding an independent tie-breaker "
                "judge."
            )
        else:
            action = DisagreementAction.ask_user
            reason = (
                f"Split votes on {criterion.id!r} could not be resolved automatically; "
                "escalating to user."
            )

        return DisagreementResolution(
            criterion_id=criterion.id,
            action=action,
            reason=reason,
            votes=list(votes),
            outcome=CheckOutcome.uncertain,
        )


__all__ = ["DisagreementResolution", "DisagreementResolver"]
