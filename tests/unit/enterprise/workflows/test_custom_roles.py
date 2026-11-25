"""Unit tests for custom RBAC role validation."""

from __future__ import annotations

import pytest

from packages.enterprise.workflows import CustomRoleRegistry, RoleValidationError


def test_rejects_unknown_and_conflicting_permissions() -> None:
    registry = CustomRoleRegistry()

    with pytest.raises(RoleValidationError, match="Unknown permissions"):
        registry.create_role("org-1", "bad-role", {"agent:run", "nonexistent:perm"})

    with pytest.raises(RoleValidationError, match="Conflicting permissions"):
        registry.create_role(
            "org-1", "sod-violator", {"deploy:execute", "deploy:approve"}
        )

    role = registry.create_role("org-1", "auditor", {"audit:read", "audit:export"})
    assert role.role_name == "auditor"
    assert "audit:read" in role.permissions
