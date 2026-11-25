"""Unit tests for multi-agent role `slide_builder`."""

from __future__ import annotations

from pathlib import Path

import yaml

from packages.agent_core.multi.role_registry import RoleRegistry
from packages.agent_core.multi.roles.slide_builder.role import (
    ROLE_SPEC,
    build_role_spec,
)


def test_slide_builder_role_spec_and_tools_manifest() -> None:
    """Role files load cleanly and match tools.yaml allowlist."""
    spec = build_role_spec()
    assert spec == ROLE_SPEC
    assert spec.name == "slide_builder"

    role_dir = Path(spec.name)
    _ = role_dir
    tools_path = (
        Path(__file__).resolve().parents[6]
        / "packages"
        / "agent_core"
        / "multi"
        / "roles"
        / "slide_builder"
        / "tools.yaml"
    )
    cfg = yaml.safe_load(tools_path.read_text(encoding="utf-8"))
    assert cfg["role"] == "slide_builder"
    assert cfg["allowed_tools"] == spec.allowed_tools

    registry = RoleRegistry([spec])
    assert registry.has("slide_builder")
