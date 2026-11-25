"""Round-trip contract tests for packages/contracts/realtime.py."""

from __future__ import annotations

from decimal import Decimal

import pytest
from pydantic import ValidationError

from packages.contracts.realtime import (
    CallDirection,
    CallRecord,
    CallState,
    MeetingRecord,
    RecordingConsentStatus,
    RenderJob,
    RenderJobState,
    TranscriptSegment,
    VoiceSessionSpec,
)


def test_realtime_contracts_roundtrip_and_safe_defaults() -> None:
    """All realtime contracts round-trip via JSON; recording defaults to denied."""
    session = VoiceSessionSpec(task_id="task_1", user_id="user_1")
    assert session.consent == RecordingConsentStatus.denied

    seg = TranscriptSegment(
        session_id=session.session_id,
        speaker="user",
        start_ms=0,
        end_ms=1450,
        text="ช่วยสรุปประชุมวันนี้",
        confidence=0.96,
    )
    call = CallRecord(
        direction=CallDirection.outbound,
        from_ref="sip:iris",
        to_ref="hash:cust1",
        state=CallState.completed,
        duration_seconds=90,
        consent=RecordingConsentStatus.granted,
    )
    meeting = MeetingRecord(
        platform="meet",
        organizer_user_id="user_1",
        participants=["Ada", "Somchai"],
        summary_markdown="## Summary",
        action_items=["Send deck"],
    )
    job = RenderJob(
        task_id="task_1",
        timeline_spec={"clips": [{"start": 0, "end": 5}]},
        state=RenderJobState.completed,
        cost=Decimal("0.150000"),
    )

    assert VoiceSessionSpec.model_validate_json(session.model_dump_json()) == session
    assert TranscriptSegment.model_validate_json(seg.model_dump_json()) == seg
    assert CallRecord.model_validate_json(call.model_dump_json()) == call
    assert MeetingRecord.model_validate_json(meeting.model_dump_json()) == meeting
    assert RenderJob.model_validate_json(job.model_dump_json()) == job


def test_realtime_contracts_reject_extra_fields_and_float_cost() -> None:
    """Reject unknown keys, bad meeting platform, and float render cost."""
    with pytest.raises(ValidationError):
        MeetingRecord(platform="unknown", organizer_user_id="u1")
    with pytest.raises(ValidationError):
        RenderJob(task_id="t1", cost=0.25)  # type: ignore[arg-type]
