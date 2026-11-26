"""Base Environment and Verifier protocols for RL training and evaluation."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class Verifier(Protocol):
    """Stateless deterministic verifier for an environment episode state."""

    family: str

    def verify(self, state: Mapping[str, Any]) -> tuple[bool, float]:
        """Return `(passed, reward)` from episode state."""
        ...


@runtime_checkable
class Environment(Protocol):
    """Standard RL environment interface compatible with generated families."""

    family: str

    @property
    def verifier(self) -> Verifier:
        """Return the environment's deterministic verifier."""
        ...

    def reset(self, task_id: str | None = None) -> dict[str, Any]:
        """Reset environment state for a fresh episode and return initial obs."""
        ...

    def step(self, action: dict[str, Any]) -> tuple[dict[str, Any], float, bool]:
        """Execute one action and return `(obs, reward, done)`."""
        ...


@dataclass(frozen=True, slots=True)
class EpisodeOutcome:
    """Summary of a completed environment episode."""

    task_id: str
    passed: bool
    reward: float
    steps: int


def run_episode(
    env: Environment,
    actions: list[dict[str, Any]],
    *,
    task_id: str | None = None,
) -> EpisodeOutcome:
    """Run a sequence of actions on an Environment and verify final outcome."""
    obs = env.reset(task_id=task_id)
    resolved_task_id = str(obs.get("task_id", task_id or "unknown"))
    reward = 0.0
    steps = 0
    for action in actions:
        obs, reward, done = env.step(action)
        steps += 1
        if done:
            break
    passed, verified_reward = env.verifier.verify(obs)
    return EpisodeOutcome(
        task_id=resolved_task_id,
        passed=passed,
        reward=verified_reward if verified_reward else reward,
        steps=steps,
    )
