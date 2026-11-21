"""Unit tests for packages/orgs/permissions.py."""

from __future__ import annotations

from packages.orgs.permissions import (
    ALL_PERMISSIONS,
    READ_PERMISSIONS,
    WRITE_PERMISSIONS,
    Permission,
    assert_unique_permissions,
)


def test_permissions_are_unique_and_partitioned() -> None:
    assert_unique_permissions()
    assert len(ALL_PERMISSIONS) == len(set(ALL_PERMISSIONS))
    assert READ_PERMISSIONS.isdisjoint(WRITE_PERMISSIONS)
    assert READ_PERMISSIONS | WRITE_PERMISSIONS == frozenset(Permission)
