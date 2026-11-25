"""Unit tests for multi-agent role `gui_operator`."""

from __future__ import annotations

from pathlib import Path

import yaml

from packages.agent_core.multi.role_registry import RoleRegistry
from packages.agent_core.multi.roles.gui_operator.role import ROLE_SPEC, build_role_spec


def test_gui_operator_role_spec_and_tools_manifest() -> None:
    """Role files load cleanly and match tools.yaml allowlist."""
    spec = build_role_spec()
    assert spec == ROLE_SPEC
    assert spec.name == "gui_operator"

    role_dir = Path(spec.name)
    _ = role_dir
    tools_path = (
        Path(__file__).resolve().parents[6]
        / "packages"
        / "agent_core"
        / "multi"
        / "roles"
        / "gui_operator"
        / "tools.yaml"
    )
    cfg = yaml.safe_load(tools_path.read_text(encoding="utf-8"))
    assert cfg["role"] == "gui_operator"
    assert cfg["allowed_tools"] == spec.allowed_tools

    registry = RoleRegistry([spec])
    assert registry.has("gui_operator")
