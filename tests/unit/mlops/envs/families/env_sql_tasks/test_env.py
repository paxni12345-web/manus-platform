"""Unit tests for `env_sql_tasks` RL environment and verifier."""

from __future__ import annotations

from packages.mlops.envs.families.env_sql_tasks.env import EnvSqlTasksEnv


def test_env_sql_tasks_reset_step_verify() -> None:
    env = EnvSqlTasksEnv()
    obs = env.reset()
    assert obs["completed"] is False
    obs2, reward, done = env.step({"kind": "complete"})
    assert obs2["completed"] is True
    assert reward == 1.0
    assert done is True
