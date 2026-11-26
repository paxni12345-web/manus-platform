"""Unit tests for `env_doc_writing` RL environment and verifier."""

from __future__ import annotations

from packages.mlops.envs.families.env_doc_writing.env import EnvDocWritingEnv


def test_env_doc_writing_reset_step_verify() -> None:
    env = EnvDocWritingEnv()
    obs = env.reset()
    assert obs["completed"] is False
    obs2, reward, done = env.step({"kind": "complete"})
    assert obs2["completed"] is True
    assert reward == 1.0
    assert done is True
