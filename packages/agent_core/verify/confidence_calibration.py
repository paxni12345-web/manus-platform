"""Confidence calibration tracker computing reliability bins, ECE, and thresholds.

Callers: Verifier calibration, report builder, telemetry.
Constraints: Pure stdlib + pydantic; zero agent_core runtime or DB imports.
"""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict, Field


class CalibrationSample(BaseModel):
    """Single historical verification outcome paired with human ground truth."""

    model_config = ConfigDict(frozen=True)

    predicted_confidence: float = Field(ge=0.0, le=1.0)
    predicted_pass: bool
    human_approved: bool


class ReliabilityBin(BaseModel):
    """Single confidence bin on a reliability calibration curve."""

    model_config = ConfigDict(frozen=True)

    bin_start: float
    bin_end: float
    count: int
    avg_confidence: float
    empirical_accuracy: float
    gap: float


class CalibrationMetrics(BaseModel):
    """Aggregated calibration metrics including ECE and uncertain threshold."""

    model_config = ConfigDict(frozen=True)

    sample_count: int
    ece: float
    bins: list[ReliabilityBin] = Field(default_factory=list)
    recommended_uncertain_threshold: float


class CalibrationTracker:
    """Tracks historical verdict confidence vs human outcomes."""

    def __init__(
        self,
        samples: Sequence[CalibrationSample] = (),
        *,
        default_threshold: float = 0.7,
        target_accuracy: float = 0.85,
    ) -> None:
        """Initialize tracker with optional historical samples."""
        self._samples: list[CalibrationSample] = list(samples)
        self._default_threshold = default_threshold
        self._target_accuracy = target_accuracy

    def record(self, sample: CalibrationSample) -> None:
        """Append a new calibration sample."""
        self._samples.append(sample)

    @property
    def sample_count(self) -> int:
        """Return total recorded sample count."""
        return len(self._samples)

    def compute_metrics(self, num_bins: int = 10) -> CalibrationMetrics:
        """Compute reliability curve bins, ECE, and calibrated uncertain threshold."""
        if num_bins < 1:
            raise ValueError("num_bins must be >= 1")
        total = len(self._samples)
        if total == 0:
            return CalibrationMetrics(
                sample_count=0,
                ece=0.0,
                bins=[],
                recommended_uncertain_threshold=self._default_threshold,
            )

        width = 1.0 / num_bins
        bins: list[ReliabilityBin] = []
        ece = 0.0

        for idx in range(num_bins):
            start = round(idx * width, 6)
            end = round((idx + 1) * width, 6)
            bucket = [
                s
                for s in self._samples
                if (
                    start <= s.predicted_confidence < end
                    or (idx == num_bins - 1 and s.predicted_confidence == 1.0)
                )
            ]
            if not bucket:
                continue
            avg_conf = sum(s.predicted_confidence for s in bucket) / len(bucket)
            correct = sum(1 for s in bucket if s.predicted_pass == s.human_approved)
            acc = correct / len(bucket)
            gap = abs(acc - avg_conf)
            ece += (len(bucket) / total) * gap
            bins.append(
                ReliabilityBin(
                    bin_start=start,
                    bin_end=end,
                    count=len(bucket),
                    avg_confidence=round(avg_conf, 6),
                    empirical_accuracy=round(acc, 6),
                    gap=round(gap, 6),
                )
            )

        threshold = self._calibrate_threshold(bins)
        return CalibrationMetrics(
            sample_count=total,
            ece=round(ece, 6),
            bins=bins,
            recommended_uncertain_threshold=threshold,
        )

    def _calibrate_threshold(self, bins: Sequence[ReliabilityBin]) -> float:
        if not bins:
            return self._default_threshold
        # Find lowest bin_start where this bin and all higher bins meet target_accuracy
        ordered = sorted(bins, key=lambda b: b.bin_start)
        for i, b in enumerate(ordered):
            if all(
                later.empirical_accuracy >= self._target_accuracy
                for later in ordered[i:]
            ):
                return b.bin_start
        return min(0.95, max(self._default_threshold, ordered[-1].bin_end))

    def should_mark_uncertain(
        self, confidence: float, *, threshold: float | None = None
    ) -> bool:
        """Return True when confidence is below the calibrated threshold."""
        active_threshold = (
            threshold
            if threshold is not None
            else self.compute_metrics().recommended_uncertain_threshold
        )
        return confidence < active_threshold


__all__ = [
    "CalibrationMetrics",
    "CalibrationSample",
    "CalibrationTracker",
    "ReliabilityBin",
]
