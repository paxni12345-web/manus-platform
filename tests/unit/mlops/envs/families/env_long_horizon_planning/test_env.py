"""Unit tests for `env_long_horizon_planning` RL environment and verifier."""

from __future__ import annotations

from packages.mlops.envs.families.env_long_horizon_planning.env import (
    EnvLongHorizonPlanningEnv,
)


def test_env_long_horizon_planning_reset_step_verify() -> None:
    env = EnvLongHorizonPlanningEnv()
    obs = env.reset()
    assert obs["completed"] is False
    obs2, reward, done = env.step({"kind": "complete"})
    assert obs2["completed"] is True
    assert reward == 1.0
    assert done is True
