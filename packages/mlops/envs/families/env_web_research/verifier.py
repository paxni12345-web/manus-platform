"""Deterministic verifier for RL environment `env_web_research`."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


class EnvWebResearchVerifier:
    """Stateless deterministic reward verifier for `env_web_research`."""

    family: str = "env_web_research"

    def verify(self, state: Mapping[str, Any]) -> tuple[bool, float]:
        """Return `(passed, reward)` strictly from synthetic episode state."""
        passed = bool(state.get("completed")) and not bool(
            state.get("policy_violation")
        )
        reward = 1.0 if passed else 0.0
        return passed, reward


__all__ = ["EnvWebResearchVerifier"]
