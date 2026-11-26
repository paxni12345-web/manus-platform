"""Unit tests for `env_api_integration_sim` RL environment and verifier."""

from __future__ import annotations

from packages.mlops.envs.families.env_api_integration_sim.env import (
    EnvApiIntegrationSimEnv,
)


def test_env_api_integration_sim_reset_step_verify() -> None:
    env = EnvApiIntegrationSimEnv()
    obs = env.reset()
    assert obs["completed"] is False
    obs2, reward, done = env.step({"kind": "complete"})
    assert obs2["completed"] is True
    assert reward == 1.0
    assert done is True
