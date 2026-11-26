"""Unit tests for TrajectoryCapturer zero-row guarantee on unconsented tasks."""

from __future__ import annotations

from packages.contracts.mlops import ConsentScope
from packages.mlops.capture.consent_filter import OrgPolicy
from packages.mlops.capture.schema import TrajectoryOutcome
from packages.mlops.capture.trajectory_capture import (
    CaptureEvent,
    InMemoryBlobWriter,
    TrajectoryCapturer,
)


def test_unconsented_task_creates_no_trajectory_and_no_blobs() -> None:
    writer = InMemoryBlobWriter()
    capturer = TrajectoryCapturer(blob_writer=writer)
    policy = OrgPolicy(org_id="org-1", allow_capture=True)
    events = (CaptureEvent(role="user", content="สวัสดีครับ"),)

    result = capturer.capture_completed_task(
        task_id="task-unconsented",
        owner_id="user-1",
        region="ap-southeast-1",
        user_scope=ConsentScope.none,
        org_policy=policy,
        events=events,
        outcome=TrajectoryOutcome.success,
    )
    assert result is None
    assert writer.blobs == {}


def test_consented_task_captures_redacted_trajectory() -> None:
    writer = InMemoryBlobWriter()
    capturer = TrajectoryCapturer(blob_writer=writer)
    policy = OrgPolicy(org_id="org-1", allow_capture=True)
    events = (
        CaptureEvent(
            role="user",
            content="Email me at user@example.com",
            observation="ok",
        ),
    )

    traj = capturer.capture_completed_task(
        task_id="task-consented",
        owner_id="user-1",
        region="ap-southeast-1",
        user_scope=ConsentScope.training_redacted,
        org_policy=policy,
        events=events,
        outcome=TrajectoryOutcome.success,
    )
    assert traj is not None
    assert len(traj.steps) == 1
    stored_text = writer.blobs[traj.steps[0].content_ref]
    assert "user@example.com" not in stored_text
    assert "[EMAIL_REDACTED]" in stored_text
