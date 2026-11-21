"""Unit tests for MemoryService facade."""

from __future__ import annotations

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.memory import MemoryQuery, MemoryScope
from packages.memory import MemoryService, ScopeContext


async def test_memory_service_save_search_forget_and_export() -> None:
    svc = MemoryService()
    ctx = ScopeContext(user_id="u1", org_id="o1")

    saved = await svc.save_memory(
        ctx, text="Prefers concise Thai summaries", scope=MemoryScope.user
    )
    hits = await svc.search_memory(
        ctx, query=MemoryQuery(text="Thai summaries", scope=MemoryScope.user, k=5)
    )
    assert len(hits) == 1
    assert "Thai summaries" in hits[0].text

    exported = svc.export_user_memory(ctx, fmt="markdown")
    assert "Thai summaries" in exported

    removed = await svc.forget_memory(ctx, item_id=saved.id, scope=MemoryScope.user)
    assert removed >= 1
    assert (
        await svc.search_memory(
            ctx, query=MemoryQuery(text="Thai summaries", scope=MemoryScope.user, k=5)
        )
        == []
    )

    with pytest.raises(AppError) as exc_info:
        await svc.save_memory(
            ctx, text="secret sk-1234567890abcdef1234", scope=MemoryScope.user
        )
    assert exc_info.value.code == ErrorCode.MEMORY_POLICY_FORBIDDEN
