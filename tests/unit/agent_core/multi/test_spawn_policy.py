"""Unit tests for packages.agent_core.multi.spawn_policy."""

from __future__ import annotations

import pytest

from packages.agent_core.multi.spawn_policy import (
    SpawnPolicy,
    SpawnPolicyViolation,
    SpawnRequest,
)


def test_subagent_cannot_request_tools_beyond_caller_allowlist() -> None:
    """Privilege escalation via subagent tool requests is rejected."""
    policy = SpawnPolicy(max_depth=2, max_width=4, max_total_agents=8)
    with pytest.raises(SpawnPolicyViolation):
        policy.validate_spawn(
            SpawnRequest(
                caller_agent_id="ag_parent",
                caller_tools=frozenset({"read_file", "search_web"}),
                requested_tools=frozenset({"read_file", "run_shell"}),
                depth=1,
                current_width=0,
                current_total_agents=1,
            )
        )


def test_spawn_policy_enforces_depth_width_and_total_caps() -> None:
    """Depth, width, and total agent caps are strictly enforced."""
    policy = SpawnPolicy(max_depth=2, max_width=2, max_total_agents=3)
    allowed = policy.validate_spawn(
        SpawnRequest(
            caller_agent_id="ag_root",
            caller_tools=frozenset({"read_file", "search_web"}),
            requested_tools=frozenset({"read_file"}),
            depth=2,
            current_width=1,
            current_total_agents=2,
        )
    )
    assert allowed == ["read_file"]

    with pytest.raises(SpawnPolicyViolation):
        policy.validate_spawn(
            SpawnRequest(
                caller_agent_id="ag_root",
                caller_tools=frozenset({"read_file"}),
                requested_tools=frozenset({"read_file"}),
                depth=3,
                current_width=0,
                current_total_agents=1,
            )
        )
