"""Unit tests for `env_shell_scripting` RL environment and verifier."""

from __future__ import annotations

from packages.mlops.envs.families.env_shell_scripting.env import EnvShellScriptingEnv


def test_env_shell_scripting_reset_step_verify() -> None:
    env = EnvShellScriptingEnv()
    obs = env.reset()
    assert obs["completed"] is False
    obs2, reward, done = env.step({"kind": "complete"})
    assert obs2["completed"] is True
    assert reward == 1.0
    assert done is True
