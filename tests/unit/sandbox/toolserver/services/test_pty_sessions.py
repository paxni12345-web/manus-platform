"""Unit tests for `packages.sandbox.toolserver.services.pty_sessions`.

Callers: Pytest B09 unit test suite.
Constraints: Tests incremental cursor reads, stdin writes, capacity limits, cleanup.
"""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from packages.sandbox.toolserver.services.pty_sessions import (
    PtySessionManager,
    RingTextBuffer,
)


def test_ring_text_buffer_trims_and_tracks_cursor() -> None:
    ring = RingTextBuffer(max_chars=1024)
    ring.append("A" * 600)
    chunk1, cur1 = ring.read_from(0, max_chars=256)
    assert len(chunk1) == 256
    assert cur1 == 256

    ring.append("B" * 600)
    # Total appended = 1200; base_offset shifted to 176.
    chunk2, cur2 = ring.read_from(cur1)
    assert cur2 == 1200
    assert chunk2.endswith("B" * 600)


def test_pty_session_incremental_read_and_capacity_limit(tmp_path: Path) -> None:
    mgr = PtySessionManager(workspace_root=tmp_path, max_sessions=2)
    try:
        sess = mgr.open_session(cwd="/workspace")
        mgr.write(sess.session_id, "printf 'PTY_%s\\n' ONE\n")
        collected = ""
        cursor = 0
        for _ in range(100):
            chunk, cursor, _, _ = mgr.read(sess.session_id, cursor=cursor)
            collected += chunk
            if "PTY_ONE" in collected:
                break
            time.sleep(0.02)
        assert "PTY_ONE" in collected

        mgr.write(sess.session_id, "printf 'PTY_%s\\n' TWO\n")
        tail = ""
        for _ in range(100):
            chunk, cursor, _, _ = mgr.read(sess.session_id, cursor=cursor)
            tail += chunk
            if "PTY_TWO" in tail:
                break
            time.sleep(0.02)
        assert "PTY_TWO" in tail
        assert "PTY_ONE" not in tail

        with pytest.raises(PermissionError):
            mgr.open_session(cwd="/etc")

        _ = mgr.open_session(cwd=".")
        with pytest.raises(RuntimeError, match="Maximum active PTY sessions"):
            mgr.open_session(cwd=".")
    finally:
        mgr.close_all()
