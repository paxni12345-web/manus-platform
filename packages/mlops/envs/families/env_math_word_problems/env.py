"""Isolated synthetic RL environment `env_math_word_problems`."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from packages.mlops.envs.families.env_math_word_problems.verifier import (
    EnvMathWordProblemsVerifier,
)


@dataclass(slots=True)
class EnvMathWordProblemsEnv:
    """Sandboxed deterministic RL environment for `env_math_word_problems`."""

    family: str = "env_math_word_problems"
    verifier: EnvMathWordProblemsVerifier = field(
        default_factory=EnvMathWordProblemsVerifier
    )
    _state: dict[str, Any] = field(default_factory=dict)

    def reset(self, task_id: str | None = None) -> dict[str, Any]:
        """Reset synthetic environment state for a fresh episode."""
        self._state = {
            "task_id": task_id or "env_math_word_problems_01",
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


__all__ = ["EnvMathWordProblemsEnv"]
