"""Progressive rollout manager enforcing shadow -> canary -> production stages."""

from __future__ import annotations

from dataclasses import dataclass

from packages.contracts.mlops import RolloutConfig, RolloutStage


class StageTransitionError(ValueError):
    """Raised when a rollout attempts to skip stages or fails promotion gates."""


@dataclass(frozen=True, slots=True)
class RolloutGateCriteria:
    min_samples: int = 100
    min_success_rate: float = 0.95
    max_error_rate: float = 0.05


@dataclass(frozen=True, slots=True)
class StageMetrics:
    samples: int
    success_rate: float
    error_rate: float


_ALLOWED_PROMOTION: dict[RolloutStage, RolloutStage] = {
    RolloutStage.shadow: RolloutStage.canary,
    RolloutStage.canary: RolloutStage.production,
}

_DEFAULT_TRAFFIC_PCT: dict[RolloutStage, int] = {
    RolloutStage.shadow: 0,
    RolloutStage.canary: 10,
    RolloutStage.production: 100,
    RolloutStage.rolled_back: 0,
}


class RolloutManager:
    """Enforces sequential shadow -> canary -> production promotion with gate checks."""

    def promote(
        self,
        config: RolloutConfig,
        target_stage: RolloutStage,
        metrics: StageMetrics,
        criteria: RolloutGateCriteria | None = None,
    ) -> RolloutConfig:
        expected_next = _ALLOWED_PROMOTION.get(config.stage)
        if expected_next is None:
            st = config.stage.value
            raise StageTransitionError(
                f"Cannot promote from non-promotable stage {st!r}."
            )
        if target_stage != expected_next:
            raise StageTransitionError(
                f"Invalid transition {config.stage.value!r}"
                f" -> {target_stage.value!r};"
                f" must progress strictly to {expected_next.value!r}."
            )

        gate = criteria or RolloutGateCriteria(
            min_success_rate=config.min_success_rate,
            max_error_rate=config.max_error_rate,
        )
        if metrics.samples < gate.min_samples:
            raise StageTransitionError(
                f"Insufficient samples ({metrics.samples} < {gate.min_samples})"
                f" for {target_stage.value}."
            )
        if metrics.success_rate < gate.min_success_rate:
            raise StageTransitionError(
                f"Success rate {metrics.success_rate:.4f}"
                f" below gate {gate.min_success_rate:.4f}."
            )
        if metrics.error_rate > gate.max_error_rate:
            raise StageTransitionError(
                f"Error rate {metrics.error_rate:.4f}"
                f" above gate {gate.max_error_rate:.4f}."
            )

        return config.model_copy(
            update={
                "stage": target_stage,
                "traffic_pct": _DEFAULT_TRAFFIC_PCT[target_stage],
                "state": "active",
            }
        )
