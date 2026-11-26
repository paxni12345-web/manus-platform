"""Unit tests for EnvRegistry."""

from __future__ import annotations

import pytest

from packages.mlops.envs.families.env_file_organization.env import (
    EnvFileOrganizationEnv,
)
from packages.mlops.envs.registry import EnvRegistry
from packages.mlops.envs.sandbox_env import SandboxEnvironment


@pytest.mark.unit
def test_env_registry_lookup_and_duplicate_id_error() -> None:
    registry = EnvRegistry()
    registry.register("file_org", "workspace", EnvFileOrganizationEnv)
    registry.register("sandbox_shell", "sandbox", SandboxEnvironment)

    assert registry.list_ids() == ("file_org", "sandbox_shell")
    assert len(registry.find_by_category("workspace")) == 1
    env = registry.create("file_org")
    assert env.family == "env_file_organization"

    with pytest.raises(ValueError, match="already registered"):
        registry.register("file_org", "workspace", EnvFileOrganizationEnv)
