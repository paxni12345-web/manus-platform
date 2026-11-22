"""Security test: cross-organization IDOR and OrgPolicy deny-by-default checks."""

from __future__ import annotations

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.memory import MemoryScope
from packages.contracts.org import OrgPolicy
from packages.memory.access_control import MemoryAction, check_memory_access
from packages.memory.scopes import ScopeContext
from packages.orgs.policy import PolicyEvaluator


@pytest.mark.security
def test_cross_org_idor_and_default_policy_denial() -> None:
    ctx_org_a = ScopeContext(user_id="u-a", org_id="org-a")
    with pytest.raises(AppError) as exc_info:
        check_memory_access(
            ctx_org_a,
            scope=MemoryScope.org,
            owner_id="org-b",
            action=MemoryAction.read,
        )
    assert exc_info.value.code == ErrorCode.AUTH_FORBIDDEN

    evaluator = PolicyEvaluator(OrgPolicy())
    decision = evaluator.check_tool("shell_exec")
    assert decision.allowed is False
