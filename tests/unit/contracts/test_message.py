"""Unit tests for Message, Role, and AttachmentRef serialization contracts.

Target: packages/contracts/message.py.
Constraints: Verifies JSON round-trip and negative attachment size rejection.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from packages.contracts.common import new_file_id, new_message_id, new_task_id, utc_now
from packages.contracts.message import AttachmentRef, Message, Role


def test_message_json_round_trip_with_attachments() -> None:
    """Message and AttachmentRef serialize and deserialize cleanly via JSON."""
    msg = Message(
        id=new_message_id(),
        task_id=new_task_id(),
        role=Role.user,
        content="Please analyze the attached CSV.",
        attachments=[
            AttachmentRef(
                file_id=new_file_id(),
                name="sales.csv",
                mime="text/csv",
                size=4096,
            )
        ],
        created_at=utc_now(),
    )
    reloaded = Message.model_validate_json(msg.model_dump_json())
    assert reloaded == msg
    assert reloaded.role == Role.user
    assert reloaded.attachments[0].name == "sales.csv"


def test_attachment_ref_rejects_negative_size() -> None:
    """AttachmentRef rejects negative byte sizes and empty file names."""
    with pytest.raises(ValidationError):
        AttachmentRef(file_id=new_file_id(), name="a.txt", mime="text/plain", size=-1)
    with pytest.raises(ValidationError):
        AttachmentRef(file_id=new_file_id(), name="", mime="text/plain", size=1)
