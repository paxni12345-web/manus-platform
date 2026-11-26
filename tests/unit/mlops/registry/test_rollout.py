"""Unit tests for rollout stage enforcement (shadow -> canary -> production)."""

from __future__ import annotations

import pytest

from packages.contracts.mlops import RolloutConfig, RolloutStage
from packages.mlops.registry.rollout import (
    RolloutManager,
    StageMetrics,
    StageTransitionError,
)


def test_rollout_enforces_shadow_to_canary_to_production_no_skip() -> None:
    mgr = RolloutManager()
    cfg = RolloutConfig(subject_type="model", subject_ref="qwen-2.5:v2")
    healthy = StageMetrics(samples=200, success_rate=0.98, error_rate=0.01)

    with pytest.raises(StageTransitionError, match="must progress strictly"):
        mgr.promote(cfg, RolloutStage.production, healthy)

    canary = mgr.promote(cfg, RolloutStage.canary, healthy)
    assert canary.stage == RolloutStage.canary
    assert canary.traffic_pct == 10

    prod = mgr.promote(canary, RolloutStage.production, healthy)
    assert prod.stage == RolloutStage.production
    assert prod.traffic_pct == 100


def test_rollout_blocks_promotion_when_gate_fails() -> None:
    mgr = RolloutManager()
    cfg = RolloutConfig(subject_type="prompt", subject_ref="sys:v3")
    failing = StageMetrics(samples=200, success_rate=0.80, error_rate=0.20)

    with pytest.raises(StageTransitionError, match="Success rate"):
        mgr.promote(cfg, RolloutStage.canary, failing)
