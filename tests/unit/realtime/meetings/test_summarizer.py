"""Unit tests for bilingual MeetingSummarizer."""

from __future__ import annotations

from packages.contracts.realtime import MeetingRecord, TranscriptSegment
from packages.realtime.meetings.summarizer import MeetingSummarizer


def test_summarizer_extracts_thai_and_english_action_items() -> None:
    segments = [
        TranscriptSegment(
            session_id="m-1",
            speaker="Somchai",
            start_ms=0,
            end_ms=2000,
            text="Action: ส่งรายงานยอดขาย Q4 ภายใน 2026-12-01",
        ),
        TranscriptSegment(
            session_id="m-1",
            speaker="Alice",
            start_ms=2000,
            end_ms=4000,
            text="TODO: update API docs by Friday",
        ),
    ]
    rec = MeetingRecord(platform="zoom", organizer_user_id="Somchai")
    summary = MeetingSummarizer().summarize(segments, record=rec)
    assert len(summary.action_items) == 2
    assert summary.action_items[0].owner == "Somchai"
    assert summary.action_items[0].due_date == "2026-12-01"
    assert summary.action_items[1].owner == "Alice"
    assert summary.action_items[1].due_date == "Friday"
    assert len(rec.action_items) == 2
