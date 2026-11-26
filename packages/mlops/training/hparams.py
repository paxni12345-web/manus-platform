"""Default hyperparameters and search spaces per training method."""

from __future__ import annotations

from dataclasses import dataclass

from packages.contracts.mlops import TrainingMethod


@dataclass(frozen=True, slots=True)
class HparamRange:
    """Numeric hyperparameter search bounds."""

    name: str
    low: float
    high: float
    log_scale: bool = False


_DEFAULTS: dict[TrainingMethod, dict[str, str | int | float | bool]] = {
    TrainingMethod.sft: {
        "learning_rate": 2e-5,
        "epochs": 3,
        "batch_size": 16,
        "warmup_ratio": 0.05,
    },
    TrainingMethod.dpo: {
        "learning_rate": 5e-6,
        "beta": 0.1,
        "epochs": 2,
        "batch_size": 8,
    },
    TrainingMethod.lora: {
        "learning_rate": 1e-4,
        "epochs": 3,
        "batch_size": 16,
        "lora_r": 16,
    },
    TrainingMethod.distill: {
        "learning_rate": 3e-5,
        "temperature": 1.5,
        "alpha": 0.5,
        "epochs": 2,
    },
}

_SEARCH_SPACES: dict[TrainingMethod, tuple[HparamRange, ...]] = {
    TrainingMethod.sft: (
        HparamRange("learning_rate", 5e-6, 5e-5, log_scale=True),
        HparamRange("epochs", 1.0, 5.0),
    ),
    TrainingMethod.dpo: (
        HparamRange("learning_rate", 1e-6, 2e-5, log_scale=True),
        HparamRange("beta", 0.05, 0.5),
    ),
    TrainingMethod.lora: (
        HparamRange("learning_rate", 5e-5, 5e-4, log_scale=True),
        HparamRange("lora_r", 8.0, 64.0),
    ),
    TrainingMethod.distill: (
        HparamRange("temperature", 1.0, 3.0),
        HparamRange("alpha", 0.2, 0.8),
    ),
}


def default_hparams(method: TrainingMethod) -> dict[str, str | int | float | bool]:
    """Return a copy of default hyperparameters for `method`."""
    return dict(_DEFAULTS[method])


def search_space_for(method: TrainingMethod) -> tuple[HparamRange, ...]:
    """Return hyperparameter search ranges for `method`."""
    return _SEARCH_SPACES[method]
