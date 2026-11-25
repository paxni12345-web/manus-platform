"""Unit tests for packages.agent_core.multi.memory_isolation."""

from __future__ import annotations

import pytest

from packages.agent_core.multi.memory_isolation import (
    MemoryIsolationBoundary,
    MemoryIsolationError,
)


def test_subagent_cannot_read_parent_secrets_or_undelegated_context() -> None:
    """Subagent attempting to read non-delegated parent keys is blocked."""
    boundary = MemoryIsolationBoundary(
        {
            "task_goal": "Summarize Q4 metrics",
            "user_api_secret": "sk-live-secret",
            "other_agent_notes": "private",
        }
    )
    view = boundary.delegate(agent_id="ag_worker", allowed_keys=["task_goal"])
    assert view.get("task_goal") == "Summarize Q4 metrics"
    assert view.keys() == ["task_goal"]

    with pytest.raises(MemoryIsolationError):
        view.get("user_api_secret")

    with pytest.raises(MemoryIsolationError):
        view.get("other_agent_notes")
