"""Contract tests for Environment implementations including generated families."""

from __future__ import annotations

import pytest

from packages.mlops.envs.base import Environment, run_episode
from packages.mlops.envs.families.env_code_fix.env import EnvCodeFixEnv
from packages.mlops.envs.families.env_file_organization.env import (
    EnvFileOrganizationEnv,
)
from packages.mlops.envs.families.env_sql_tasks.env import EnvSqlTasksEnv
from packages.mlops.envs.sandbox_env import SandboxEnvironment


@pytest.mark.unit
@pytest.mark.parametrize(
    "env_factory",
    [
        EnvFileOrganizationEnv,
        EnvCodeFixEnv,
        EnvSqlTasksEnv,
        SandboxEnvironment,
    ],
)
def test_environments_satisfy_contract(env_factory: type[Environment]) -> None:
    env = env_factory()
    assert isinstance(env, Environment)
    obs = env.reset(task_id="contract_01")
    assert obs["task_id"] == "contract_01"

    outcome = run_episode(
        env,
        [{"kind": "inspect"}, {"kind": "complete"}],
        task_id="contract_01",
    )
    assert outcome.passed is True
    assert outcome.reward == 1.0
    assert outcome.steps == 2
