"""Pure-Python CPU-runnable tiny step trainer and local TRL/PEFT adapter."""

from __future__ import annotations

import json
import random
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from packages.mlops.training.providers.base import OfflineProviderAdapter


@dataclass(frozen=True, slots=True)
class TinyTrainingSample:
    """Tiny numeric feature/target sample for CPU smoke training."""

    features: tuple[float, ...]
    target: float


@dataclass(frozen=True, slots=True)
class TinyTrainingResult:
    """Output of a deterministic CPU-runnable tiny training loop."""

    initial_loss: float
    final_loss: float
    steps_run: int
    weights: tuple[float, ...]
    checkpoint_path: Path | None = None


def run_tiny_training_steps(
    samples: Sequence[TinyTrainingSample],
    *,
    epochs: int = 10,
    learning_rate: float = 0.05,
    seed: int = 42,
    output_dir: Path | None = None,
) -> TinyTrainingResult:
    """Run a pure-Python CPU gradient descent loop on tiny samples."""
    if not samples:
        raise ValueError("samples must not be empty")
    dim = len(samples[0].features)
    rng = random.Random(seed)  # noqa: S311
    weights = [rng.uniform(-0.1, 0.1) for _ in range(dim)]

    def mse_loss(w: list[float]) -> float:
        total = 0.0
        for s in samples:
            pred = sum(wi * xi for wi, xi in zip(w, s.features, strict=True))
            total += (pred - s.target) ** 2
        return total / len(samples)

    initial_loss = round(mse_loss(weights), 6)
    steps_run = 0
    for _ in range(epochs):
        for s in samples:
            pred = sum(wi * xi for wi, xi in zip(weights, s.features, strict=True))
            err = pred - s.target
            for idx, xi in enumerate(s.features):
                weights[idx] -= learning_rate * 2.0 * err * xi
            steps_run += 1

    final_loss = round(mse_loss(weights), 6)
    ckpt_path: Path | None = None
    if output_dir is not None:
        output_dir.mkdir(parents=True, exist_ok=True)
        ckpt_path = output_dir / "tiny_trl_checkpoint.json"
        ckpt_path.write_text(
            json.dumps(
                {
                    "weights": [round(w, 6) for w in weights],
                    "initial_loss": initial_loss,
                    "final_loss": final_loss,
                    "steps_run": steps_run,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    return TinyTrainingResult(
        initial_loss=initial_loss,
        final_loss=final_loss,
        steps_run=steps_run,
        weights=tuple(round(w, 6) for w in weights),
        checkpoint_path=ckpt_path,
    )


class LocalTrlTrainingProvider(OfflineProviderAdapter):
    """Local CPU/GPU-compatible offline TRL/PEFT provider adapter."""

    name: str = "local_trl"
