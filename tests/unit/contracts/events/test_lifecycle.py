"""Unit tests for lifecycle event schemas and JSON round-trips.

Target: packages/contracts/events/lifecycle.py.
Constraints: Covers all 6 lifecycle events and BudgetWarning pct (80|95) rule.
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from pydantic import ValidationError

from packages.contracts.common import new_event_id, new_file_id, new_task_id, utc_now
from packages.contracts.errors import ErrorCode, ErrorDetail
from packages.contracts.events.lifecycle import (
    BudgetWarning,
    BudgetWarningEvent,
    ErrorEvent,
    ErrorEventPayload,
    TaskCancelled,
    TaskCancelledEvent,
    TaskDone,
    TaskDoneEvent,
    TaskFailed,
    TaskFailedEvent,
    TaskStarted,
    TaskStartedEvent,
)
from packages.contracts.files import FileRef


def test_all_six_lifecycle_events_round_trip() -> None:
    """Every lifecycle event class serializes and deserializes cleanly via JSON."""
    tid = new_task_id()
    ts = utc_now()
    deliverable = FileRef(
        id=new_file_id(),
        task_id=tid,
        path="out/report.pdf",
        mime="application/pdf",
        size=2048,
        storage_key="tasks/t1/report.pdf",
        is_deliverable=True,
    )
    err = ErrorDetail(code=ErrorCode.TOOL_TIMEOUT, message="Timed out", retryable=True)

    events = [
        TaskStartedEvent(
            id=new_event_id(),
            task_id=tid,
            seq=1,
            ts=ts,
            payload=TaskStarted(mode="deep", prompt_preview="Research EVs"),
        ),
        TaskDoneEvent(
            id=new_event_id(),
            task_id=tid,
            seq=2,
            ts=ts,
            payload=TaskDone(
                summary="Done",
                deliverables=[deliverable],
                assumptions=["2026 data"],
            ),
        ),
        TaskFailedEvent(
            id=new_event_id(),
            task_id=tid,
            seq=3,
            ts=ts,
            payload=TaskFailed(error=err),
        ),
        TaskCancelledEvent(
            id=new_event_id(),
            task_id=tid,
            seq=4,
            ts=ts,
            payload=TaskCancelled(reason="user_requested"),
        ),
        BudgetWarningEvent(
            id=new_event_id(),
            task_id=tid,
            seq=5,
            ts=ts,
            payload=BudgetWarning(
                pct=80,
                spent_usd=Decimal("0.80"),
                limit_usd=Decimal("1.00"),
            ),
        ),
        ErrorEvent(
            id=new_event_id(),
            task_id=tid,
            seq=6,
            ts=ts,
            payload=ErrorEventPayload(error=err),
        ),
    ]
    for evt in events:
        reloaded = type(evt).model_validate_json(evt.model_dump_json())
        assert reloaded == evt


def test_budget_warning_rejects_invalid_percentage() -> None:
    """BudgetWarning.pct only accepts 80 or 95."""
    with pytest.raises(ValidationError):
        BudgetWarning(
            pct=50,  # type: ignore[arg-type]
            spent_usd=Decimal("0.50"),
            limit_usd=Decimal("1.00"),
        )
