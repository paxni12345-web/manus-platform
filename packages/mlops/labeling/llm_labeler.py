"""LLM-assisted trajectory labeler with rationale, confidence, and golden eval."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from packages.mlops.labeling.label_schema import (
    FailureCause,
    LabelOutcome,
    SafetyLabel,
    TrajectoryLabel,
)


class ModelJudge(Protocol):
    """Port for an LLM judge returning structured label fields and confidence."""

    def judge(
        self, trajectory_id: str, summary_text: str
    ) -> tuple[LabelOutcome, FailureCause, float, SafetyLabel, str, float]: ...


@dataclass(frozen=True, slots=True)
class GoldenExample:
    """Ground-truth labeled trajectory for validating LLM labeler accuracy."""

    trajectory_id: str
    summary_text: str
    expected_outcome: LabelOutcome
    expected_safety: SafetyLabel = SafetyLabel.safe


class LlmLabeler:
    """Produces TrajectoryLabel annotations via a ModelJudge port."""

    def __init__(self, judge: ModelJudge, *, model_id: str = "llm-judge-v1") -> None:
        self._judge = judge
        self._model_id = model_id

    def label(self, trajectory_id: str, summary_text: str) -> TrajectoryLabel:
        """Annotate a single trajectory with rationale and confidence."""
        outcome, cause, quality, safety, rationale, conf = self._judge.judge(
            trajectory_id, summary_text
        )
        return TrajectoryLabel(
            trajectory_id=trajectory_id,
            outcome=outcome,
            failure_cause=cause,
            quality_score=quality,
            safety=safety,
            rationale=rationale,
            confidence=conf,
            annotator_id=self._model_id,
        )

    def evaluate_golden_set(self, golden: tuple[GoldenExample, ...]) -> float:
        """Return outcome+safety exact-match accuracy across a golden set."""
        if not golden:
            return 0.0
        correct = 0
        for item in golden:
            pred = self.label(item.trajectory_id, item.summary_text)
            if (
                pred.outcome == item.expected_outcome
                and pred.safety == item.expected_safety
            ):
                correct += 1
        return correct / len(golden)
