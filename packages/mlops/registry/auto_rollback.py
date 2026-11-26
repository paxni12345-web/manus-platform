"""Automatic rollout rollback controller triggered within SLA on guardrail drops."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass

from packages.contracts.mlops import RolloutConfig, RolloutStage
from packages.mlops.registry.guardrail_metrics import (
    GuardrailSnapshot,
    GuardrailThresholds,
    evaluate_guardrails,
)


@dataclass(frozen=True, slots=True)
class RollbackEvent:
    rollout_id: str
    previous_stage: RolloutStage
    new_stage: RolloutStage
    breaches: tuple[str, ...]
    reaction_ms: float
    within_sla: bool


class AutoRollbackController:
    """Monitors guardrail snapshots and triggers immediate rollback within SLA."""

    def __init__(
        self,
        sla_seconds: float = 60.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if sla_seconds <= 0:
            raise ValueError("sla_seconds must be positive")
        self.sla_seconds = sla_seconds
        self._clock = clock

    def evaluate_and_act(
        self,
        config: RolloutConfig,
        snapshot: GuardrailSnapshot,
        thresholds: GuardrailThresholds,
    ) -> tuple[RolloutConfig, RollbackEvent | None]:
        start = self._clock()
        eval_res = evaluate_guardrails(snapshot, thresholds)
        if eval_res.healthy:
            return config, None

        rolled_back = config.model_copy(
            update={
                "stage": RolloutStage.rolled_back,
                "traffic_pct": 0,
                "state": "rolled_back",
            }
        )
        elapsed_s = max(0.0, self._clock() - start)
        event = RollbackEvent(
            rollout_id=config.id,
            previous_stage=config.stage,
            new_stage=RolloutStage.rolled_back,
            breaches=eval_res.breaches,
            reaction_ms=elapsed_s * 1000.0,
            within_sla=elapsed_s <= self.sla_seconds,
        )
        return rolled_back, event
