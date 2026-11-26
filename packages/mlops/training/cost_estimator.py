"""Pre-training cost estimator returning bounded low/expected/high USD ranges."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from packages.contracts.mlops import TrainingJobSpec, TrainingMethod

_METHOD_USD_PER_1M_TOKENS: dict[TrainingMethod, Decimal] = {
    TrainingMethod.lora: Decimal("1.20"),
    TrainingMethod.sft: Decimal("2.50"),
    TrainingMethod.dpo: Decimal("3.20"),
    TrainingMethod.distill: Decimal("4.00"),
}

_PROVIDER_MULTIPLIER: dict[str, Decimal] = {
    "local_trl": Decimal("0.20"),
    "together": Decimal("1.00"),
    "fireworks": Decimal("0.95"),
    "modal": Decimal("1.10"),
    "vertex": Decimal("1.25"),
}


@dataclass(frozen=True, slots=True)
class CostEstimate:
    """Estimated USD cost range before submitting a training job."""

    low_usd: Decimal
    expected_usd: Decimal
    high_usd: Decimal
    currency: str = "USD"

    def covers(self, actual_usd: Decimal) -> bool:
        """Return True if `actual_usd` falls within `[low_usd, high_usd]`."""
        return self.low_usd <= actual_usd <= self.high_usd


def estimate_training_cost(
    spec: TrainingJobSpec,
    *,
    dataset_tokens: int,
    epochs: int = 1,
) -> CostEstimate:
    """Estimate training cost interval from method, provider, tokens, and epochs."""
    if dataset_tokens <= 0:
        raise ValueError(f"dataset_tokens must be positive, got {dataset_tokens}")
    if epochs <= 0:
        raise ValueError(f"epochs must be positive, got {epochs}")

    rate = _METHOD_USD_PER_1M_TOKENS[spec.method]
    mult = _PROVIDER_MULTIPLIER.get(spec.provider, Decimal("1.00"))
    millions = Decimal(dataset_tokens * epochs) / Decimal("1000000")
    expected = (rate * mult * millions).quantize(Decimal("0.01"))
    if expected < Decimal("0.01"):
        expected = Decimal("0.01")
    low = (expected * Decimal("0.75")).quantize(Decimal("0.01"))
    high = (expected * Decimal("1.35")).quantize(Decimal("0.01"))
    return CostEstimate(low_usd=low, expected_usd=expected, high_usd=high)
