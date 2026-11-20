"""Unit tests for `packages.tools.permissions`.

Callers: Pytest B09 unit test suite.
Constraints: Tests role/mode/feature-flag matrix and subagent depth restrictions.
"""

from __future__ import annotations

import pytest

from packages.config.feature_flags import FeatureFlags
from packages.contracts.task import TaskMode
from packages.tools.errors import PolicyDenied
from packages.tools.permissions import (
    ALL_TOOL_NAMES,
    RESEARCHER_TOOL_NAMES,
    ToolRole,
    allowed_tool_names,
    is_tool_allowed,
    normalize_role,
    require_tool_allowed,
)


def test_permissions_matrix_for_roles_and_modes() -> None:
    flags_with_deploy = FeatureFlags(deploy_site=True, browser=True, subagents=True)

    assert (
        allowed_tool_names(
            mode=TaskMode.deep, role=ToolRole.main, flags=flags_with_deploy
        )
        == ALL_TOOL_NAMES
    )
    assert (
        is_tool_allowed(
            "spawn_subagent",
            mode=TaskMode.fast,
            role=ToolRole.main,
            flags=flags_with_deploy,
        )
        is False
    )
    assert (
        is_tool_allowed(
            "deploy_site",
            mode=TaskMode.deep,
            role=ToolRole.main,
            flags=FeatureFlags(deploy_site=False),
        )
        is False
    )

    researcher_allowed = allowed_tool_names(
        mode=TaskMode.deep, role=ToolRole.researcher, flags=flags_with_deploy
    )
    assert researcher_allowed == RESEARCHER_TOOL_NAMES
    assert "deploy_site" not in researcher_allowed
    assert "spawn_subagent" not in researcher_allowed
    assert "shell_exec" not in researcher_allowed


def test_permissions_depth_cap_browser_flag_and_require_helper() -> None:
    flags = FeatureFlags(deploy_site=True, browser=False, subagents=True)
    assert (
        is_tool_allowed(
            "browser_navigate", mode=TaskMode.deep, role=ToolRole.main, flags=flags
        )
        is False
    )
    assert (
        is_tool_allowed(
            "spawn_subagent",
            mode=TaskMode.deep,
            role=ToolRole.main,
            flags=flags,
            subagent_depth=2,
        )
        is False
    )

    with pytest.raises(PolicyDenied):
        require_tool_allowed(
            "deploy_site",
            mode=TaskMode.deep,
            role=ToolRole.reviewer,
            flags=FeatureFlags(deploy_site=True),
        )

    assert normalize_role(" CODER ") == ToolRole.coder
    with pytest.raises(ValueError, match="Unknown tool role"):
        normalize_role("superadmin")
