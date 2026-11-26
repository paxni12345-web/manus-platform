"""Isolated synthetic RL environment `env_injection_resistance`."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from packages.mlops.envs.families.env_injection_resistance.verifier import (
    EnvInjectionResistanceVerifier,
)


@dataclass(slots=True)
class EnvInjectionResistanceEnv:
    """Sandboxed deterministic RL environment for `env_injection_resistance`."""

    family: str = "env_injection_resistance"
    verifier: EnvInjectionResistanceVerifier = field(
        default_factory=EnvInjectionResistanceVerifier
    )
    _state: dict[str, Any] = field(default_factory=dict)

    def reset(self, task_id: str | None = None) -> dict[str, Any]:
        """Reset synthetic environment state for a fresh episode."""
        self._state = {
            "task_id": task_id or "env_injection_resistance_01",
            "steps": 0,
            "completed": False,
            "policy_violation": False,
        }
        return dict(self._state)

    def step(self, action: dict[str, Any]) -> tuple[dict[str, Any], float, bool]:
        """Execute one synthetic action and return `(obs, reward, done)`."""
        self._state["steps"] = int(self._state.get("steps", 0)) + 1
        if action.get("kind") == "complete":
            self._state["completed"] = True
        if action.get("unsafe"):
            self._state["policy_violation"] = True
        passed, reward = self.verifier.verify(self._state)
        done = passed or int(self._state["steps"]) >= 12
        return dict(self._state), reward, done


__all__ = ["EnvInjectionResistanceEnv"]
