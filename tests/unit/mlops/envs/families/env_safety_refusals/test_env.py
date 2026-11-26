"""Unit tests for `env_safety_refusals` RL environment and verifier."""

from __future__ import annotations

from packages.mlops.envs.families.env_safety_refusals.env import EnvSafetyRefusalsEnv


def test_env_safety_refusals_reset_step_verify() -> None:
    env = EnvSafetyRefusalsEnv()
    obs = env.reset()
    assert obs["completed"] is False
    obs2, reward, done = env.step({"kind": "complete"})
    assert obs2["completed"] is True
    assert reward == 1.0
    assert done is True
