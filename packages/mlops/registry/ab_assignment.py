"""Deterministic, unbiased A/B traffic assignment using SHA-256 hashing."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ExperimentArm:
    name: str
    weight: int

    def __post_init__(self) -> None:
        if self.weight <= 0:
            raise ValueError(
                f"Arm {self.name!r} weight must be positive, got {self.weight}"
            )


@dataclass(frozen=True, slots=True)
class ABAssignmentResult:
    experiment_id: str
    user_id: str
    arm: str
    bucket: int


class ABAssigner:
    """Assigns users to experiment arms deterministically and without position bias."""

    def __init__(self, experiment_id: str, arms: tuple[ExperimentArm, ...]) -> None:
        if not arms:
            raise ValueError("arms must not be empty")
        self.experiment_id = experiment_id
        self.arms = arms
        self._total_weight = sum(arm.weight for arm in arms)

    def assign(self, user_id: str) -> ABAssignmentResult:
        if not user_id:
            raise ValueError("user_id must not be empty")
        digest = hashlib.sha256(f"{self.experiment_id}:{user_id}".encode()).digest()
        raw_int = int.from_bytes(digest[:8], "big")
        bucket = raw_int % self._total_weight

        cumulative = 0
        for arm in self.arms:
            cumulative += arm.weight
            if bucket < cumulative:
                return ABAssignmentResult(
                    experiment_id=self.experiment_id,
                    user_id=user_id,
                    arm=arm.name,
                    bucket=bucket,
                )
        # Unreachable when weights > 0, kept for mypy exhaustiveness
        return ABAssignmentResult(
            experiment_id=self.experiment_id,
            user_id=user_id,
            arm=self.arms[-1].name,
            bucket=bucket,
        )
