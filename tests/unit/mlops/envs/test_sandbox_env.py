"""Unit tests for SandboxEnvironment lifecycle and guaranteed cleanup."""

from __future__ import annotations

import pytest

from packages.mlops.envs.sandbox_env import (
    InMemorySandboxBackend,
    SandboxEnvironment,
)


@pytest.mark.unit
def test_sandbox_closed_after_episode_completion() -> None:
    backend = InMemorySandboxBackend()
    env = SandboxEnvironment(backend=backend, max_steps=5)
    env.reset("t_01")
    assert len(backend.active_sessions) == 1

    _, _, done = env.step({"kind": "write_file", "path": "a.txt", "content": "hi"})
    assert done is False
    assert len(backend.active_sessions) == 1

    _, reward, done = env.step({"kind": "complete"})
    assert done is True
    assert reward == 1.0
    assert len(backend.active_sessions) == 0
    assert len(backend.closed_sessions) == 1


@pytest.mark.unit
def test_sandbox_closed_on_context_exit_or_error() -> None:
    backend = InMemorySandboxBackend()
    with SandboxEnvironment(backend=backend) as env:
        env.reset("t_02")
        assert len(backend.active_sessions) == 1
    assert len(backend.active_sessions) == 0
    assert len(backend.closed_sessions) == 1
