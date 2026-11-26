"""SFT dataset builder accepting only successful, passing-score trajectories."""

from __future__ import annotations

from dataclasses import dataclass

from packages.mlops.capture.schema import TrajectoryOutcome


@dataclass(frozen=True, slots=True)
class SftCandidate:
    """Candidate trajectory record for SFT conversion."""

    trajectory_id: str
    prompt: str
    response: str
    outcome: TrajectoryOutcome
    judge_score: float


@dataclass(frozen=True, slots=True)
class SftExample:
    """Formatted supervised fine-tuning example."""

    trajectory_id: str
    messages: tuple[dict[str, str], ...]
    judge_score: float


class SftBuilder:
    """Builds SFT examples exclusively from successful, high-scoring tasks."""

    def __init__(self, *, min_score: float = 0.75) -> None:
        self._min_score = min_score

    def build(self, candidates: tuple[SftCandidate, ...]) -> tuple[SftExample, ...]:
        """Convert eligible candidates; drop failures and low-scoring runs."""
        examples: list[SftExample] = []
        for cand in candidates:
            if cand.outcome != TrajectoryOutcome.success:
                continue
            if cand.judge_score < self._min_score:
                continue
            if not cand.prompt.strip() or not cand.response.strip():
                continue
            examples.append(
                SftExample(
                    trajectory_id=cand.trajectory_id,
                    messages=(
                        {"role": "user", "content": cand.prompt},
                        {"role": "assistant", "content": cand.response},
                    ),
                    judge_score=cand.judge_score,
                )
            )
        return tuple(examples)
