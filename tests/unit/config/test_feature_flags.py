"""Unit tests for FeatureFlags defaults, env/DB overrides, and tool filtering.

Target: packages/config/feature_flags.py.
Constraints: Verifies disabled flags hide gated tools and fast mode gates subagents.
"""

from __future__ import annotations

import pytest

from packages.config.feature_flags import BROWSER_TOOL_NAMES, FeatureFlags
from packages.contracts.task import TaskMode
from packages.contracts.tool import RiskLevel, ToolSpec

pytestmark = pytest.mark.unit


def _make_spec(name: str) -> ToolSpec:
    return ToolSpec(
        name=name,
        description=f"Test spec for {name}",
        json_schema={"type": "object", "properties": {}},
        risk=RiskLevel.low,
        timeout_s=30,
    )


def test_feature_flags_defaults_and_disabled_flags_hide_tools() -> None:
    """Default flags enable subagents+browser and hide deploy_site from toolsets."""
    flags = FeatureFlags()
    assert flags.subagents is True
    assert flags.browser is True
    assert flags.deploy_site is False

    specs = [
        _make_spec("shell_exec"),
        _make_spec("file_read"),
        _make_spec("browser_navigate"),
        _make_spec("browser_click"),
        _make_spec("spawn_subagent"),
        _make_spec("deploy_site"),
    ]
    visible_default = [s.name for s in flags.filter_tools(specs)]
    assert "deploy_site" not in visible_default
    assert "browser_navigate" in visible_default
    assert "spawn_subagent" in visible_default

    browser_disabled = FeatureFlags(browser=False, subagents=False, deploy_site=True)
    visible_names = browser_disabled.filter_tool_names(
        ["shell_exec", *sorted(BROWSER_TOOL_NAMES), "spawn_subagent", "deploy_site"]
    )
    assert visible_names == ["shell_exec", "deploy_site"]


def test_feature_flags_from_env_db_overrides_and_task_mode() -> None:
    """Env flags load cleanly, DB overrides merge, and fast mode disables subagents."""
    flags = FeatureFlags.from_env(
        environ={
            "FEATURE_SUBAGENTS_ENABLED": "true",
            "FEATURE_BROWSER_ENABLED": "false",
            "FEATURE_DEPLOY_SITE_ENABLED": "yes",
        },
        db_overrides={"browser": True, "custom_beta": True},
    )
    assert flags.browser is True
    assert flags.deploy_site is True
    assert flags.is_enabled("custom_beta") is True
    assert flags.is_enabled("nonexistent") is False

    assert flags.is_tool_enabled("spawn_subagent", mode=TaskMode.deep) is True
    assert flags.is_tool_enabled("spawn_subagent", mode=TaskMode.fast) is False
    assert flags.is_tool_enabled("shell_exec", mode=TaskMode.fast) is True

    with pytest.raises(ValueError, match="FEATURE_BROWSER_ENABLED"):
        FeatureFlags.from_env(environ={"FEATURE_BROWSER_ENABLED": "maybe"})


def test_ext2_feature_flags_default_off_and_env_override() -> None:
    """All 12 Ext2 feature flags default to False and toggle via env/DB overrides."""
    flags = FeatureFlags()
    ext2_names = (
        "ext2_verify",
        "ext2_security_taint",
        "ext2_policy_lang",
        "ext2_costplan",
        "ext2_context",
        "ext2_browser",
        "ext2_spec_connectors",
        "ext2_llm_cascade",
        "ext2_channels",
        "ext2_thai",
        "ext2_line_ext",
        "ext2_templates",
        "ext_sso",
        "ext_billing",
        "ext_sandbox_prod",
        "ext_admin",
        "ext_mobile",
        "ext_sdks",
        "ext2_skills_lib",
        "ext2_tools_ext2",
        "ext2_sandbox_ext2",
        "ext2_multi_agent",
        "ext2_learning",
        "ext2_realtime",
        "ext2_enterprise",
        "ext2_dlp",
        "ext2_legal_hold",
        "ext2_byok",
        "ext2_siem",
        "ext2_marketplace",
        "ext2_partners",
        "ext2_sdks",
        "ext2_gui_agent",
        "ext2_mlops",
    )
    for name in ext2_names:
        assert getattr(flags, name) is False
        assert flags.is_enabled(name) is False

    enabled = FeatureFlags.from_env(
        environ={"FEATURE_EXT2_VERIFY_ENABLED": "true"},
        db_overrides={"ext2_channels": True},
    )
    assert enabled.ext2_verify is True
    assert enabled.is_enabled("ext2_verify") is True
    assert enabled.ext2_channels is True
    assert enabled.ext2_thai is False
