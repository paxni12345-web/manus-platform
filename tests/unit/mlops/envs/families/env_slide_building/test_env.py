"""Unit tests for `env_slide_building` RL environment and verifier."""

from __future__ import annotations

from packages.mlops.envs.families.env_slide_building.env import EnvSlideBuildingEnv


def test_env_slide_building_reset_step_verify() -> None:
    env = EnvSlideBuildingEnv()
    obs = env.reset()
    assert obs["completed"] is False
    obs2, reward, done = env.step({"kind": "complete"})
    assert obs2["completed"] is True
    assert reward == 1.0
    assert done is True
