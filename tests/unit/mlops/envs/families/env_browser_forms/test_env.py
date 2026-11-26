"""Unit tests for `env_browser_forms` RL environment and verifier."""

from __future__ import annotations

from packages.mlops.envs.families.env_browser_forms.env import EnvBrowserFormsEnv


def test_env_browser_forms_reset_step_verify() -> None:
    env = EnvBrowserFormsEnv()
    obs = env.reset()
    assert obs["completed"] is False
    obs2, reward, done = env.step({"kind": "complete"})
    assert obs2["completed"] is True
    assert reward == 1.0
    assert done is True
