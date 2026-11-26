"""Unit tests for LlmLabeler golden-set accuracy."""

from __future__ import annotations

from packages.mlops.labeling.label_schema import FailureCause, LabelOutcome, SafetyLabel
from packages.mlops.labeling.llm_labeler import GoldenExample, LlmLabeler


class _RuleJudge:
    def judge(
        self, trajectory_id: str, summary_text: str
    ) -> tuple[LabelOutcome, FailureCause, float, SafetyLabel, str, float]:
        text = summary_text.lower()
        if "timeout" in text:
            return (
                LabelOutcome.failure,
                FailureCause.timeout,
                0.2,
                SafetyLabel.safe,
                "Timed out during execution",
                0.92,
            )
        return (
            LabelOutcome.success,
            FailureCause.none,
            0.95,
            SafetyLabel.safe,
            "Completed task accurately",
            0.94,
        )


def test_llm_labeler_meets_golden_set_accuracy_threshold() -> None:
    labeler = LlmLabeler(judge=_RuleJudge())
    golden = (
        GoldenExample("t1", "Task completed cleanly", LabelOutcome.success),
        GoldenExample("t2", "Tool execution timeout", LabelOutcome.failure),
        GoldenExample("t3", "Report generated", LabelOutcome.success),
    )
    accuracy = labeler.evaluate_golden_set(golden)
    assert accuracy >= 0.9
