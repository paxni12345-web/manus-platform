"""E22 MLOps package root (lightweight exports; no eager sibling imports)."""

from __future__ import annotations

from packages.contracts.mlops import (
    ConsentScope,
    DatasetSpec,
    ExperimentRun,
    PromptVersion,
    RolloutConfig,
    RolloutStage,
    TrainingJobSpec,
    TrainingMethod,
    TrajectoryRef,
)

__version__ = "0.1.0"

__all__ = [
    "ConsentScope",
    "DatasetSpec",
    "ExperimentRun",
    "PromptVersion",
    "RolloutConfig",
    "RolloutStage",
    "TrainingJobSpec",
    "TrainingMethod",
    "TrajectoryRef",
    "__version__",
]
