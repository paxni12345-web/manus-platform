"""Unit tests for `env_web_research` RL environment and verifier."""

from __future__ import annotations

from packages.mlops.envs.families.env_web_research.env import EnvWebResearchEnv


def test_env_web_research_reset_step_verify() -> None:
    env = EnvWebResearchEnv()
    obs = env.reset()
    assert obs["completed"] is False
    obs2, reward, done = env.step({"kind": "complete"})
    assert obs2["completed"] is True
    assert reward == 1.0
    assert done is True
