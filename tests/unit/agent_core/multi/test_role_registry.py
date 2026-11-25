"""Unit tests for packages.agent_core.multi.role_registry."""

from __future__ import annotations

import pytest

from packages.agent_core.multi.role_registry import RoleNotFoundError, RoleRegistry
from packages.contracts.multi import RoleSpec


def test_unregistered_role_cannot_be_invoked() -> None:
    """Looking up an unregistered role raises RoleNotFoundError."""
    registry = RoleRegistry()
    registry.register(
        RoleSpec(
            name="researcher",
            title="Researcher",
            prompt="Research topics.",
            allowed_tools=["search_web"],
        )
    )
    assert registry.has("researcher")
    assert registry.is_tool_allowed("researcher", "search_web")
    assert not registry.is_tool_allowed("researcher", "run_shell")

    with pytest.raises(RoleNotFoundError):
        registry.get("nonexistent_role")


def test_default_registry_contains_standard_roles() -> None:
    """Default registry includes planner, researcher, coder, and reviewer."""
    registry = RoleRegistry.default()
    names = {role.name for role in registry.list_roles()}
    assert {"planner", "researcher", "coder", "reviewer"}.issubset(names)
