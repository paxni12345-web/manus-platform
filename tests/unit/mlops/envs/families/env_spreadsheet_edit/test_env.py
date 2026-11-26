"""Unit tests for `env_spreadsheet_edit` RL environment and verifier."""

from __future__ import annotations

from packages.mlops.envs.families.env_spreadsheet_edit.env import EnvSpreadsheetEditEnv


def test_env_spreadsheet_edit_reset_step_verify() -> None:
    env = EnvSpreadsheetEditEnv()
    obs = env.reset()
    assert obs["completed"] is False
    obs2, reward, done = env.step({"kind": "complete"})
    assert obs2["completed"] is True
    assert reward == 1.0
    assert done is True
