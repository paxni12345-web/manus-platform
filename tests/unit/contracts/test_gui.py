"""Tests for E20 GUI session, action, recording, and takeover contracts."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from packages.contracts.common import TaskId, new_ulid
from packages.contracts.gui import (
    GuiActionKind,
    GuiActionOutcome,
    GuiActionSpec,
    GuiEnvKind,
    GuiRecordingPolicy,
    GuiSession,
    GuiSessionState,
    GuiStepRecord,
    GuiTakeoverTrigger,
)


def test_gui_session_and_step_defaults() -> None:
    session = GuiSession(task_id=TaskId(new_ulid()), env_kind=GuiEnvKind.linux_desktop)
    assert session.state == GuiSessionState.starting
    step = GuiStepRecord(
        session_id=session.id,
        step_index=0,
        action=GuiActionSpec(kind=GuiActionKind.click, x=120, y=240),
    )
    assert step.action.kind == GuiActionKind.click
    assert step.ok is True


def test_gui_action_rejects_out_of_bounds_coordinates() -> None:
    with pytest.raises(ValidationError):
        GuiActionSpec(kind=GuiActionKind.click, x=9000, y=100)


def test_gui_takeover_and_recording_defaults() -> None:
    policy = GuiRecordingPolicy()
    assert policy.consent_granted is False
    assert policy.mask_sensitive_regions is True
    outcome = GuiActionOutcome(
        ok=False,
        error="Human takeover required",
        takeover_required=GuiTakeoverTrigger.captcha,
        screen_changed=False,
    )
    assert outcome.takeover_required == GuiTakeoverTrigger.captcha
