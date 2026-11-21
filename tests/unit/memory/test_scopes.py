"""Unit tests for ScopeContext owner resolution."""

from __future__ import annotations

import pytest

from packages.contracts.memory import MemoryScope
from packages.memory.scopes import ScopeContext


def test_scope_context_resolves_owners_and_requires_ids() -> None:
    ctx = ScopeContext(user_id="u1", org_id="o1", task_id="t1")
    assert ctx.owner_id_for(MemoryScope.user) == "u1"
    assert ctx.owner_id_for(MemoryScope.org) == "o1"
    assert ctx.owner_id_for(MemoryScope.task) == "t1"
    assert len(ctx.visible_owners()) == 3

    user_only = ScopeContext(user_id="u1")
    with pytest.raises(ValueError, match="org_id"):
        user_only.owner_id_for(MemoryScope.org)
    with pytest.raises(ValueError, match="task_id"):
        user_only.owner_id_for(MemoryScope.task)
