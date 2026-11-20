"""Unit tests for packages/agent_core/subagent_roles.py."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.agent_core.subagent_roles import (
    MAX_SUBAGENT_DEPTH,
    SubagentDepthError,
    WorkspaceIsolation,
    build_subagent_prompt,
    check_subagent_depth,
    get_subagent_role,
    list_subagent_roles,
    resolve_role_tools,
    resolve_role_workspace,
)
from packages.config.feature_flags import FeatureFlags
from packages.contracts.task import TaskMode
from packages.tools.permissions import CODER_TOOL_NAMES, RESEARCHER_TOOL_NAMES


def test_role_presets_and_toolset_scoping() -> None:
    """Role presets match expected toolsets and enforce read-only restrictions."""
    assert set(list_subagent_roles()) >= {"coder", "researcher", "reviewer", "verifier"}

    researcher = get_subagent_role("research")
    assert researcher.name == "researcher"
    assert researcher.default_tools == RESEARCHER_TOOL_NAMES
    assert "spawn_subagent" not in researcher.default_tools
    assert "deploy_site" not in researcher.default_tools

    coder = get_subagent_role("coder")
    assert coder.default_tools == CODER_TOOL_NAMES
    assert "shell_exec" in coder.default_tools
    assert "spawn_subagent" not in coder.default_tools

    reviewer = get_subagent_role("review")
    assert reviewer.read_only_workspace is True
    assert "file_write" not in reviewer.default_tools
    assert "file_edit" not in reviewer.default_tools
    assert "file_read" in reviewer.default_tools

    with pytest.raises(ValueError, match="Unknown subagent role"):
        get_subagent_role("admin_superuser")


def test_resolve_role_tools_respects_allowlist_and_feature_flags() -> None:
    """Explicit allowlists, mode/flags, and depth caps filter role tools accurately."""
    scoped = resolve_role_tools(
        "researcher",
        mode=TaskMode.deep,
        flags=FeatureFlags(browser=False),
        explicit_tools=["web_search", "browser_navigate", "shell_exec", "file_read"],
        subagent_depth=1,
    )
    assert scoped == frozenset({"web_search", "file_read"})

    with pytest.raises(SubagentDepthError):
        resolve_role_tools("coder", subagent_depth=MAX_SUBAGENT_DEPTH + 1)


def test_workspace_isolation_and_depth_guard(tmp_path: Path) -> None:
    """Workspace isolation and depth guard cap at MAX_SUBAGENT_DEPTH."""
    assert check_subagent_depth(0) == 1
    assert check_subagent_depth(1) == 2
    with pytest.raises(SubagentDepthError):
        check_subagent_depth(MAX_SUBAGENT_DEPTH)

    assert (
        resolve_role_workspace(
            "reviewer", parent_workspace=tmp_path, subagent_id="sub_1"
        )
        == tmp_path
    )
    assert (
        get_subagent_role("reviewer").workspace_isolation
        == WorkspaceIsolation.read_only
    )
    assert (
        resolve_role_workspace("coder", parent_workspace=tmp_path, subagent_id="sub_2")
        == tmp_path / ".subagents" / "sub_2"
    )


def test_build_subagent_prompt_renders_role_templates() -> None:
    """Subagent prompt loader renders researcher, coder, and reviewer templates."""
    for role_name in ("researcher", "coder", "reviewer"):
        prompt = build_subagent_prompt(
            role_name, tools=["file_read"], response_language="en"
        )
        assert f"Role: `{role_name}`" in prompt
        assert "file_read" in prompt
        assert "Response language: `en`" in prompt
