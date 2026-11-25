"""Unit tests for TranscriptStore deletion and retention."""

from __future__ import annotations

from packages.contracts.realtime import TranscriptSegment
from packages.realtime.voice.transcript_store import TranscriptStore


def test_transcript_store_delete_leaves_zero_segments() -> None:
    store = TranscriptStore()
    store.add_segment(
        TranscriptSegment(
            session_id="sess-1", speaker="user", start_ms=0, end_ms=500, text="สวัสดี"
        )
    )
    assert len(store.get_segments("sess-1")) == 1
    assert "สวัสดี" in store.export_markdown("sess-1")

    removed = store.delete_session("sess-1")
    assert removed == 1
    assert store.get_segments("sess-1") == []
    assert store.export_markdown("sess-1") == ""
