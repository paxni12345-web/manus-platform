"""Unit tests for packages.agent_core.multi.workspace_locks."""

from __future__ import annotations

import pytest

from packages.agent_core.multi.workspace_locks import (
    DeadlockError,
    WorkspaceLockManager,
)


def test_simulated_deadlock_is_detected_and_resolved() -> None:
    """A circular wait between two agents immediately raises DeadlockError."""
    locks = WorkspaceLockManager()
    locks.acquire("file_a.py", "ag_1")
    locks.acquire("file_b.py", "ag_2")

    # Simulate ag_1 waiting on file_b.py (held by ag_2)
    locks._waiting_for["ag_1"] = "file_b.py"  # noqa: SLF001

    with pytest.raises(DeadlockError):
        locks.acquire("file_a.py", "ag_2")

    locks.release_all("ag_1")
    locks.acquire("file_a.py", "ag_2")
    assert locks.owner_of("file_a.py") == "ag_2"
