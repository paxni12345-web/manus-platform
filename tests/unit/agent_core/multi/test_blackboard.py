"""Unit tests for packages.agent_core.multi.blackboard."""

from __future__ import annotations

import pytest

from packages.agent_core.multi.blackboard import (
    Blackboard,
    BlackboardAccessError,
    BlackboardConflictError,
)
from packages.contracts.multi import RoleSpec


def test_blackboard_denies_unauthorized_role_write() -> None:
    """Roles without write permission cannot mutate the blackboard."""
    board = Blackboard.from_roles(
        [
            RoleSpec(
                name="researcher",
                title="Researcher",
                prompt="Gather facts.",
                can_write_blackboard=True,
            ),
            RoleSpec(
                name="observer",
                title="Observer",
                prompt="Watch only.",
                can_write_blackboard=False,
            ),
        ]
    )
    with pytest.raises(BlackboardAccessError):
        board.write(
            key="finding_1",
            value={"summary": "unauthorized"},
            author_agent_id="ag_obs",
            author_role="observer",
        )
    assert board.read("finding_1") is None


def test_blackboard_optimistic_concurrency_prevents_silent_overwrite() -> None:
    """Concurrent writes with stale version fail instead of overwriting."""
    board = Blackboard(writable_roles=["researcher", "analyst"])
    v1 = board.write(
        key="revenue",
        value=100,
        author_agent_id="ag_1",
        author_role="researcher",
    )
    assert v1.version == 1

    v2 = board.write(
        key="revenue",
        value=120,
        author_agent_id="ag_2",
        author_role="analyst",
        expected_version=1,
    )
    assert v2.version == 2

    with pytest.raises(BlackboardConflictError):
        board.write(
            key="revenue",
            value=999,
            author_agent_id="ag_1",
            author_role="researcher",
            expected_version=1,
        )

    with pytest.raises(BlackboardConflictError):
        board.write(
            key="revenue",
            value=999,
            author_agent_id="ag_1",
            author_role="researcher",
            expected_version=None,
        )

    current = board.read("revenue")
    assert current is not None
    assert current.value == 120
    assert current.version == 2
