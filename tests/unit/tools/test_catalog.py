"""Unit tests for `packages.tools.catalog`.

Callers: Pytest B09 unit test suite.
Constraints: Verifies all 26 built-in tools load and mode/role counts match matrix.
"""

from __future__ import annotations

from packages.config.feature_flags import FeatureFlags
from packages.contracts.task import TaskMode
from packages.tools.catalog import (
    BUILTIN_TOOL_MODULES,
    build_toolset,
    discover_builtin_tools,
    discover_tool_specs,
    list_toolset_names,
)
from packages.tools.permissions import (
    CODER_TOOL_NAMES,
    RESEARCHER_TOOL_NAMES,
    ToolRole,
)


def test_catalog_discovers_all_26_builtin_tools_and_specs() -> None:
    assert len(BUILTIN_TOOL_MODULES) == 26
    tools = discover_builtin_tools()
    specs = discover_tool_specs()

    expected_names = {name for name, _ in BUILTIN_TOOL_MODULES}
    assert {tool.name for tool in tools} == expected_names
    assert set(specs.keys()) == expected_names


def test_catalog_build_toolset_counts_by_mode_role_and_flags() -> None:
    fast_default = build_toolset(mode=TaskMode.fast, role=ToolRole.default)
    assert len(fast_default) == 24
    assert "spawn_subagent" not in fast_default
    assert "deploy_site" not in fast_default

    deep_default = build_toolset(
        mode=TaskMode.deep,
        role=ToolRole.default,
        flags=FeatureFlags(deploy_site=True, browser=True, subagents=True),
    )
    assert len(deep_default) == 26
    assert "spawn_subagent" in deep_default
    assert "deploy_site" in deep_default

    researcher_reg = build_toolset(mode=TaskMode.deep, role=ToolRole.researcher)
    assert set(researcher_reg.names()) == RESEARCHER_TOOL_NAMES

    coder_names = list_toolset_names(mode=TaskMode.deep, role=ToolRole.coder)
    assert set(coder_names) == CODER_TOOL_NAMES

    no_browser = build_toolset(
        mode=TaskMode.deep,
        role=ToolRole.main,
        flags=FeatureFlags(browser=False, deploy_site=True, subagents=True),
    )
    assert len(no_browser) == 19
    assert not any(name.startswith("browser_") for name in no_browser.names())
