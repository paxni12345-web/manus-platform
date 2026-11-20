"""Unit tests for AskUser, UserMessage, and approval gate interaction events.

Target: packages/contracts/events/interaction.py.
Constraints: Empty AskUser.options rejects allow_free_text=False.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from packages.contracts.common import (
    new_approval_id,
    new_event_id,
    new_message_id,
    new_task_id,
    new_user_id,
    utc_now,
)
from packages.contracts.events.interaction import (
    ApprovalRequested,
    ApprovalRequestedEvent,
    ApprovalResolved,
    ApprovalResolvedEvent,
    AskUser,
    AskUserEvent,
    UserMessage,
    UserMessageEvent,
)
from packages.contracts.tool import RiskLevel


def test_ask_user_empty_options_requires_free_text() -> None:
    """Empty AskUser.options implies free text and rejects allow_free_text=False."""
    free_text = AskUser(question="What target audience should the report address?")
    assert free_text.options == []
    assert free_text.allow_free_text is True
    assert free_text.is_free_text_only is True

    with pytest.raises(ValidationError):
        AskUser(question="Pick one", options=[], allow_free_text=False)

    preset = AskUser(
        question="Choose format", options=["PDF", "DOCX"], allow_free_text=False
    )
    assert preset.is_free_text_only is False


def test_all_four_interaction_events_round_trip() -> None:
    """All 4 human-in-the-loop event classes serialize and deserialize cleanly."""
    tid = new_task_id()
    uid = new_user_id()
    aid = new_approval_id()
    ts = utc_now()

    events = [
        AskUserEvent(
            id=new_event_id(),
            task_id=tid,
            seq=1,
            ts=ts,
            payload=AskUser(question="Continue?"),
        ),
        UserMessageEvent(
            id=new_event_id(),
            task_id=tid,
            seq=2,
            ts=ts,
            payload=UserMessage(message_id=new_message_id(), content="Yes, continue"),
        ),
        ApprovalRequestedEvent(
            id=new_event_id(),
            task_id=tid,
            seq=3,
            ts=ts,
            payload=ApprovalRequested(
                approval_id=aid,
                action="deploy_site(name='coffee')",
                risk=RiskLevel.high,
                expires_at=ts,
            ),
        ),
        ApprovalResolvedEvent(
            id=new_event_id(),
            task_id=tid,
            seq=4,
            ts=ts,
            payload=ApprovalResolved(approval_id=aid, approved=True, resolved_by=uid),
        ),
    ]
    for evt in events:
        reloaded = type(evt).model_validate_json(evt.model_dump_json())
        assert reloaded == evt
