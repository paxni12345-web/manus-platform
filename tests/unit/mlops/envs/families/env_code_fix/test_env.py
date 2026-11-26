"""Unit tests for `env_code_fix` RL environment and verifier."""

from __future__ import annotations

from packages.mlops.envs.families.env_code_fix.env import EnvCodeFixEnv


def test_env_code_fix_reset_step_verify() -> None:
    env = EnvCodeFixEnv()
    obs = env.reset()
    assert obs["completed"] is False
    obs2, reward, done = env.step({"kind": "complete"})
    assert obs2["completed"] is True
    assert reward == 1.0
    assert done is True
