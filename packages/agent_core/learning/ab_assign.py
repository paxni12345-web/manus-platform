"""Deterministic per-user A/B variant assignment for prompts and models.

Callers: agent_core/learning/__init__.py, agent_core/runtime.py.
Constraints: Same (user_id, experiment_id) always maps to the same variant.
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ABAssignment:
    """Deterministic A/B experiment assignment for a user."""

    experiment_id: str
    user_id: str
    variant: str
    bucket: int


def assign_ab_variant(
    user_id: str,
    experiment_id: str,
    variants: Sequence[str] = ("control", "treatment"),
) -> ABAssignment:
    """Deterministically assign user_id to one of variants using SHA-256."""
    if not variants:
        raise ValueError("variants must not be empty")
    digest = hashlib.sha256(f"{experiment_id}:{user_id}".encode()).digest()
    bucket = int.from_bytes(digest[:4], "big") % 10000
    idx = bucket % len(variants)
    return ABAssignment(
        experiment_id=experiment_id,
        user_id=user_id,
        variant=variants[idx],
        bucket=bucket,
    )
