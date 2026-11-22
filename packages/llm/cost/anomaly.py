"""Spend anomaly detector catching agent loops, huge prompts, and cost spikes.

Callers: LLM client, runtime guardrails, and unit tests.
Constraints: Strictly Decimal USD math (no floats).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class AnomalyConfig:
    """Thresholds for detecting abnormal LLM spend or looping behavior."""

    max_step_cost_usd: Decimal = Decimal("0.50")
    max_prompt_tokens: int = 80_000
    loop_repeat_threshold: int = 3


@dataclass(frozen=True, slots=True)
class CostEvent:
    """Single LLM step observation evaluated for cost anomalies."""

    step_index: int
    tokens_in: int
    cost_usd: Decimal
    request_fingerprint: str


@dataclass(frozen=True, slots=True)
class AnomalyReport:
    """Result of evaluating a CostEvent against recent history."""

    is_anomalous: bool
    reasons: tuple[str, ...]
    repeat_count: int


class AnomalyDetector:
    """Detects oversized prompts, single-step cost spikes, and repeated-call loops."""

    def __init__(self, config: AnomalyConfig | None = None) -> None:
        self._config = config or AnomalyConfig()
        self._fingerprints: dict[str, int] = {}

    def observe(self, event: CostEvent) -> AnomalyReport:
        """Record CostEvent and return AnomalyReport flagging any violations."""
        reasons: list[str] = []
        count = self._fingerprints.get(event.request_fingerprint, 0) + 1
        self._fingerprints[event.request_fingerprint] = count

        if event.cost_usd > self._config.max_step_cost_usd:
            reasons.append("step_cost_spike")
        if event.tokens_in > self._config.max_prompt_tokens:
            reasons.append("oversized_prompt")
        if count >= self._config.loop_repeat_threshold:
            reasons.append("repeated_loop_detected")

        return AnomalyReport(
            is_anomalous=bool(reasons),
            reasons=tuple(reasons),
            repeat_count=count,
        )

    def reset(self) -> None:
        """Clear accumulated fingerprint counters."""
        self._fingerprints.clear()


__all__ = ["AnomalyConfig", "AnomalyDetector", "AnomalyReport", "CostEvent"]
