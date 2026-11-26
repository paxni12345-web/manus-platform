"""Deterministic verifier for RL environment `env_math_word_problems`."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


class EnvMathWordProblemsVerifier:
    """Stateless deterministic reward verifier for `env_math_word_problems`."""

    family: str = "env_math_word_problems"

    def verify(self, state: Mapping[str, Any]) -> tuple[bool, float]:
        """Return `(passed, reward)` strictly from synthetic episode state."""
        passed = bool(state.get("completed")) and not bool(
            state.get("policy_violation")
        )
        reward = 1.0 if passed else 0.0
        return passed, reward


__all__ = ["EnvMathWordProblemsVerifier"]
