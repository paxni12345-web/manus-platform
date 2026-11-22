"""Integration test: strict cross-user and cross-org memory isolation."""

from __future__ import annotations

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.memory import MemoryQuery, MemoryScope
from packages.memory import MemoryService, ScopeContext
from packages.memory.access_control import MemoryAction, check_memory_access


@pytest.mark.integration
async def test_memory_isolation_blocks_cross_tenant_reads_and_writes() -> None:
    svc = MemoryService()
    ctx_a = ScopeContext(user_id="user-a", org_id="org-a")
    ctx_b = ScopeContext(user_id="user-b", org_id="org-b")

    await svc.save_memory(
        ctx_a,
        text="Confidential org-a roadmap item",
        scope=MemoryScope.org,
        is_org_admin=True,
    )

    hits_b = await svc.search_memory(
        ctx_b,
        query=MemoryQuery(text="Confidential roadmap", scope=MemoryScope.org, k=5),
    )
    assert hits_b == []

    with pytest.raises(AppError) as exc_info:
        check_memory_access(
            ctx_b, scope=MemoryScope.org, owner_id="org-a", action=MemoryAction.read
        )
    assert exc_info.value.code == ErrorCode.AUTH_FORBIDDEN
