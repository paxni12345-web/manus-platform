"""Unit tests for memory read/write/delete access control."""

from __future__ import annotations

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.memory import MemoryScope
from packages.memory.access_control import MemoryAction, check_memory_access
from packages.memory.scopes import ScopeContext


def test_memory_access_blocks_cross_owner_and_non_admin_org_writes() -> None:
    ctx = ScopeContext(user_id="u1", org_id="o1")
    check_memory_access(
        ctx, scope=MemoryScope.user, owner_id="u1", action=MemoryAction.write
    )
    check_memory_access(
        ctx, scope=MemoryScope.org, owner_id="o1", action=MemoryAction.read
    )

    with pytest.raises(AppError) as exc_cross:
        check_memory_access(
            ctx, scope=MemoryScope.user, owner_id="u2", action=MemoryAction.read
        )
    assert exc_cross.value.code == ErrorCode.AUTH_FORBIDDEN

    with pytest.raises(AppError) as exc_org:
        check_memory_access(
            ctx,
            scope=MemoryScope.org,
            owner_id="o1",
            action=MemoryAction.write,
            is_org_admin=False,
        )
    assert exc_org.value.code == ErrorCode.ORG_PERMISSION_DENIED

    check_memory_access(
        ctx,
        scope=MemoryScope.org,
        owner_id="o1",
        action=MemoryAction.delete,
        is_org_admin=True,
    )
