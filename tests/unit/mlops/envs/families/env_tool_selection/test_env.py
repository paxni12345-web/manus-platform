"""Unit tests for `env_tool_selection` RL environment and verifier."""

from __future__ import annotations

from packages.mlops.envs.families.env_tool_selection.env import EnvToolSelectionEnv


def test_env_tool_selection_reset_step_verify() -> None:
    env = EnvToolSelectionEnv()
    obs = env.reset()
    assert obs["completed"] is False
    obs2, reward, done = env.step({"kind": "complete"})
    assert obs2["completed"] is True
    assert reward == 1.0
    assert done is True
