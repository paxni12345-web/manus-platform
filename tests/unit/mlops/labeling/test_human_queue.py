"""Unit tests for HumanReviewQueue redaction enforcement."""

from __future__ import annotations

from packages.mlops.labeling.human_queue import HumanReviewQueue
from packages.mlops.labeling.label_schema import (
    FailureCause,
    LabelOutcome,
    SafetyLabel,
    TrajectoryLabel,
)


def test_human_reviewer_sees_only_redacted_content() -> None:
    queue = HumanReviewQueue(confidence_threshold=0.8, sample_rate_pct=0)
    low_conf = TrajectoryLabel(
        trajectory_id="t-uncertain",
        outcome=LabelOutcome.partial,
        failure_cause=FailureCause.instruction_misunderstood,
        quality_score=0.5,
        safety=SafetyLabel.safe,
        rationale="Unclear user intent",
        confidence=0.45,
        annotator_id="llm-judge-v1",
    )
    item = queue.maybe_enqueue(
        trajectory_id="t-uncertain",
        raw_or_text="Contact alice@example.com or 081-234-5678",
        model_label=low_conf,
    )
    assert item is not None
    assert "alice@example.com" not in item.redacted_text
    assert "081-234-5678" not in item.redacted_text
    assert "[EMAIL_REDACTED]" in item.redacted_text
    assert "[PHONE_REDACTED]" in item.redacted_text
