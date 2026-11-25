"""Evidence-backed arbitration when multiple agents give conflicting answers."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class CandidateAnswer:
    """Single agent answer with supporting evidence and confidence weight."""

    agent_id: str
    answer: str
    evidence: list[str] = field(default_factory=list)
    confidence: float = 1.0


@dataclass(frozen=True, slots=True)
class ArbitrationOutcome:
    """Resolved decision accompanied by rationale and supporting evidence."""

    winner: str
    rationale: str
    evidence: list[str]
    method: str


class Arbitrator:
    """Resolves conflicting agent answers using evidence-weighted vote or judge."""

    @staticmethod
    def arbitrate(
        candidates: Sequence[CandidateAnswer],
        *,
        judge: Callable[[Sequence[CandidateAnswer]], ArbitrationOutcome] | None = None,
    ) -> ArbitrationOutcome:
        """Select a winning answer with explicit rationale and evidence."""
        if not candidates:
            raise ValueError("Cannot arbitrate empty candidate list.")

        if judge is not None:
            return judge(candidates)

        scores: dict[str, float] = defaultdict(float)
        evidence_by_answer: dict[str, list[str]] = defaultdict(list)

        for cand in candidates:
            evidence_bonus = 0.25 * len(cand.evidence)
            scores[cand.answer] += cand.confidence + evidence_bonus
            for ev in cand.evidence:
                if ev not in evidence_by_answer[cand.answer]:
                    evidence_by_answer[cand.answer].append(ev)

        winner = max(scores, key=lambda ans: scores[ans])
        win_evidence = evidence_by_answer[winner]
        rationale = (
            f"Selected {winner!r} with evidence-weighted score {scores[winner]:.2f} "
            f"backed by {len(win_evidence)} evidence item(s)."
        )
        return ArbitrationOutcome(
            winner=winner,
            rationale=rationale,
            evidence=win_evidence,
            method="evidence_weighted_vote",
        )


__all__ = ["ArbitrationOutcome", "Arbitrator", "CandidateAnswer"]
