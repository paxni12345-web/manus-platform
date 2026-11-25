"""Unit tests for apps/worker/voice_worker.py verifying clean hangup on crash."""

from __future__ import annotations

import pytest

from apps.worker.voice_worker import VoiceWorker
from packages.contracts.realtime import VoiceSessionSpec


@pytest.mark.asyncio
async def test_voice_worker_shutdown_hangs_up_all_active_sessions() -> None:
    """Worker crash/shutdown must cleanly disconnect all hosted sessions."""
    hangups: list[tuple[str, str]] = []

    async def _on_hangup(session_id: str, reason: str) -> None:
        hangups.append((session_id, reason))

    worker = VoiceWorker(on_hangup=_on_hangup)
    s1 = VoiceSessionSpec(session_id="vs_01", task_id="t1", user_id="u1")
    s2 = VoiceSessionSpec(session_id="vs_02", task_id="t2", user_id="u2")
    await worker.start_session(s1)
    await worker.start_session(s2)
    assert sorted(worker.active_session_ids) == ["vs_01", "vs_02"]

    closed = await worker.shutdown(reason="worker_crashed")
    assert closed == 2
    assert worker.active_session_ids == []
    assert sorted(hangups) == [
        ("vs_01", "worker_crashed"),
        ("vs_02", "worker_crashed"),
    ]

    # Idempotent: second shutdown does not double-hangup
    assert await worker.shutdown(reason="worker_crashed") == 0
