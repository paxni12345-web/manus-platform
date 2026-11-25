"""Unit tests for packages.agent_core.multi.arbitration."""

from __future__ import annotations

from packages.agent_core.multi.arbitration import Arbitrator, CandidateAnswer


def test_arbitration_includes_rationale_and_evidence() -> None:
    """Arbitrator picks the best-supported answer with rationale and evidence."""
    outcome = Arbitrator.arbitrate(
        [
            CandidateAnswer(
                agent_id="ag_1",
                answer="PostgreSQL",
                evidence=["ACID transactions", "JSONB + RLS support"],
                confidence=0.9,
            ),
            CandidateAnswer(
                agent_id="ag_2",
                answer="CSV",
                evidence=[],
                confidence=0.8,
            ),
        ]
    )
    assert outcome.winner == "PostgreSQL"
    assert len(outcome.evidence) == 2
    assert "evidence" in outcome.rationale.lower()
