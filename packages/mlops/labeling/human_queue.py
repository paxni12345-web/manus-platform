"""Human review queue ensuring reviewers only ever see redacted content."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

from packages.mlops.capture.redaction import TrajectoryRedactor
from packages.mlops.labeling.label_schema import TrajectoryLabel


@dataclass(frozen=True, slots=True)
class HumanReviewItem:
    """Redacted item queued for human annotation/verification."""

    trajectory_id: str
    redacted_text: str
    reason: str
    model_label: TrajectoryLabel | None = None


@dataclass(slots=True)
class HumanReviewQueue:
    """Queues low-confidence or sampled items after mandatory PII redaction."""

    confidence_threshold: float = 0.75
    sample_rate_pct: int = 10
    redactor: TrajectoryRedactor = field(default_factory=TrajectoryRedactor)
    _queue: list[HumanReviewItem] = field(default_factory=list)

    def maybe_enqueue(
        self,
        *,
        trajectory_id: str,
        raw_or_text: str,
        model_label: TrajectoryLabel | None = None,
    ) -> HumanReviewItem | None:
        """Enqueue if confidence is below threshold or deterministic sample hits."""
        reason: str | None = None
        if (
            model_label is not None
            and model_label.confidence < self.confidence_threshold
        ):
            reason = "low_confidence"
        elif self._in_sample(trajectory_id):
            reason = "random_audit"
        if reason is None:
            return None

        redacted = self.redactor.redact_text(raw_or_text).text
        item = HumanReviewItem(
            trajectory_id=trajectory_id,
            redacted_text=redacted,
            reason=reason,
            model_label=model_label,
        )
        self._queue.append(item)
        return item

    def pop_next(self) -> HumanReviewItem | None:
        """Pop the next redacted item for human review."""
        if not self._queue:
            return None
        return self._queue.pop(0)

    def pending(self) -> tuple[HumanReviewItem, ...]:
        """Return all pending review items."""
        return tuple(self._queue)

    def _in_sample(self, trajectory_id: str) -> bool:
        if self.sample_rate_pct <= 0:
            return False
        bucket = (
            int(hashlib.sha256(trajectory_id.encode("utf-8")).hexdigest()[:8], 16) % 100
        )
        return bucket < self.sample_rate_pct
