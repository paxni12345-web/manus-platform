"""Unit tests for automatic rollback within SLA on guardrail degradation."""

from __future__ import annotations

from packages.contracts.mlops import RolloutConfig, RolloutStage
from packages.mlops.registry.auto_rollback import AutoRollbackController
from packages.mlops.registry.guardrail_metrics import (
    GuardrailSnapshot,
    GuardrailThresholds,
)


def test_auto_rollback_triggers_within_sla_when_guardrail_drops() -> None:
    ticks = iter([100.0, 100.25])
    controller = AutoRollbackController(sla_seconds=5.0, clock=lambda: next(ticks))

    cfg = RolloutConfig(
        subject_type="model",
        subject_ref="agent-v2",
        stage=RolloutStage.canary,
        traffic_pct=10,
    )
    degraded = GuardrailSnapshot(
        success_rate=0.82,
        avg_cost_usd=0.20,
        p95_latency_ms=1200.0,
        complaint_rate=0.01,
    )
    thresholds = GuardrailThresholds(min_success_rate=0.95)

    updated, event = controller.evaluate_and_act(cfg, degraded, thresholds)

    assert event is not None
    assert updated.stage == RolloutStage.rolled_back
    assert updated.traffic_pct == 0
    assert event.within_sla is True
    assert event.reaction_ms <= 5000.0
    assert len(event.breaches) == 1
