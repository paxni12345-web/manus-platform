"""Unit tests for `env_thai_qa` RL environment and verifier."""

from __future__ import annotations

from packages.mlops.envs.families.env_thai_qa.env import EnvThaiQaEnv


def test_env_thai_qa_reset_step_verify() -> None:
    env = EnvThaiQaEnv()
    obs = env.reset()
    assert obs["completed"] is False
    obs2, reward, done = env.step({"kind": "complete"})
    assert obs2["completed"] is True
    assert reward == 1.0
    assert done is True
