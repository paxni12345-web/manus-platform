"""Unit tests for `env_file_organization` RL environment and verifier."""

from __future__ import annotations

from packages.mlops.envs.families.env_file_organization.env import (
    EnvFileOrganizationEnv,
)


def test_env_file_organization_reset_step_verify() -> None:
    env = EnvFileOrganizationEnv()
    obs = env.reset()
    assert obs["completed"] is False
    obs2, reward, done = env.step({"kind": "complete"})
    assert obs2["completed"] is True
    assert reward == 1.0
    assert done is True
