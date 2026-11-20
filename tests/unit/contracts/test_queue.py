"""Unit tests for QueueEnvelope and QueueMessageType contracts.

Target: packages/contracts/queue.py.
Constraints: Enforces non-empty idempotency_key, trace_id, and attempt >= 1.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from packages.contracts.common import new_task_id, utc_now
from packages.contracts.queue import QueueEnvelope, QueueMessageType


def test_queue_envelope_round_trip() -> None:
    """QueueEnvelope serializes and deserializes task.run/cancel/resume messages."""
    env = QueueEnvelope(
        message_type=QueueMessageType.task_run,
        task_id=new_task_id(),
        idempotency_key="task:01J0:run:1",
        attempt=1,
        trace_id="trace-abc-123",
        payload={"mode": "fast"},
        enqueued_at=utc_now(),
    )
    reloaded = QueueEnvelope.model_validate_json(env.model_dump_json())
    assert reloaded == env
    assert reloaded.message_type == QueueMessageType.task_run


@pytest.mark.parametrize("bad_key", ["", "   "])
def test_queue_envelope_requires_non_empty_idempotency_key(bad_key: str) -> None:
    """QueueEnvelope rejects empty or whitespace-only idempotency_key."""
    with pytest.raises(ValidationError):
        QueueEnvelope(
            message_type=QueueMessageType.task_resume,
            task_id=new_task_id(),
            idempotency_key=bad_key,
            trace_id="trace-1",
        )


def test_queue_envelope_requires_attempt_ge_one_and_trace_id() -> None:
    """QueueEnvelope rejects attempt < 1 or blank trace_id."""
    with pytest.raises(ValidationError):
        QueueEnvelope(
            message_type=QueueMessageType.task_cancel,
            task_id=new_task_id(),
            idempotency_key="k1",
            attempt=0,
            trace_id="trace-1",
        )
    with pytest.raises(ValidationError):
        QueueEnvelope(
            message_type=QueueMessageType.task_cancel,
            task_id=new_task_id(),
            idempotency_key="k1",
            trace_id=" ",
        )
