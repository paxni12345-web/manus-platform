"""Guardrail metrics evaluation for success rate, cost, latency, and user complaints."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class GuardrailSnapshot:
    success_rate: float
    avg_cost_usd: float
    p95_latency_ms: float
    complaint_rate: float
    observed_at_epoch_s: float = 0.0


@dataclass(frozen=True, slots=True)
class GuardrailThresholds:
    min_success_rate: float = 0.95
    max_avg_cost_usd: float = 0.50
    max_p95_latency_ms: float = 3000.0
    max_complaint_rate: float = 0.02


@dataclass(frozen=True, slots=True)
class GuardrailEvaluation:
    healthy: bool
    breaches: tuple[str, ...]


def evaluate_guardrails(
    snapshot: GuardrailSnapshot,
    thresholds: GuardrailThresholds,
) -> GuardrailEvaluation:
    """Check whether all guardrail metrics remain within configured thresholds."""
    breaches: list[str] = []
    if snapshot.success_rate < thresholds.min_success_rate:
        breaches.append(
            f"success_rate={snapshot.success_rate:.4f}"
            f" < {thresholds.min_success_rate:.4f}"
        )
    if snapshot.avg_cost_usd > thresholds.max_avg_cost_usd:
        breaches.append(
            f"avg_cost_usd={snapshot.avg_cost_usd:.4f}"
            f" > {thresholds.max_avg_cost_usd:.4f}"
        )
    if snapshot.p95_latency_ms > thresholds.max_p95_latency_ms:
        breaches.append(
            f"p95_latency_ms={snapshot.p95_latency_ms:.1f}"
            f" > {thresholds.max_p95_latency_ms:.1f}"
        )
    if snapshot.complaint_rate > thresholds.max_complaint_rate:
        breaches.append(
            f"complaint_rate={snapshot.complaint_rate:.4f}"
            f" > {thresholds.max_complaint_rate:.4f}"
        )
    return GuardrailEvaluation(healthy=not breaches, breaches=tuple(breaches))
