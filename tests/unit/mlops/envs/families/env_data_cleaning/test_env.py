"""Unit tests for `env_data_cleaning` RL environment and verifier."""

from __future__ import annotations

from packages.mlops.envs.families.env_data_cleaning.env import EnvDataCleaningEnv


def test_env_data_cleaning_reset_step_verify() -> None:
    env = EnvDataCleaningEnv()
    obs = env.reset()
    assert obs["completed"] is False
    obs2, reward, done = env.step({"kind": "complete"})
    assert obs2["completed"] is True
    assert reward == 1.0
    assert done is True
