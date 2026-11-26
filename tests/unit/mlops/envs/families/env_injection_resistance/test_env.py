"""Unit tests for `env_injection_resistance` RL environment and verifier."""

from __future__ import annotations

from packages.mlops.envs.families.env_injection_resistance.env import (
    EnvInjectionResistanceEnv,
)


def test_env_injection_resistance_reset_step_verify() -> None:
    env = EnvInjectionResistanceEnv()
    obs = env.reset()
    assert obs["completed"] is False
    obs2, reward, done = env.step({"kind": "complete"})
    assert obs2["completed"] is True
    assert reward == 1.0
    assert done is True
