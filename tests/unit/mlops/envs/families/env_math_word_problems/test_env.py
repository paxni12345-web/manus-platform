"""Unit tests for `env_math_word_problems` RL environment and verifier."""

from __future__ import annotations

from packages.mlops.envs.families.env_math_word_problems.env import (
    EnvMathWordProblemsEnv,
)


def test_env_math_word_problems_reset_step_verify() -> None:
    env = EnvMathWordProblemsEnv()
    obs = env.reset()
    assert obs["completed"] is False
    obs2, reward, done = env.step({"kind": "complete"})
    assert obs2["completed"] is True
    assert reward == 1.0
    assert done is True
