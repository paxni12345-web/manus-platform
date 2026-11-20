"""Unit tests for agent reasoning, plan update, and subagent events.

Target: packages/contracts/events/agent.py.
Constraints: Validates Thought delta stitching and PlanUpdated invariants.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from packages.contracts.common import new_event_id, new_task_id, utc_now
from packages.contracts.events.agent import (
    PlanUpdated,
    PlanUpdatedEvent,
    SubagentFinished,
    SubagentFinishedEvent,
    SubagentStarted,
    SubagentStartedEvent,
    Thought,
    ThoughtEvent,
    accumulate_thoughts,
)
from packages.contracts.plan import Plan, TodoItem, TodoStatus


def test_thought_deltas_accumulate_and_reject_empty_thought() -> None:
    """Streaming Thought deltas concatenate cleanly; empty Thought raises error."""
    with pytest.raises(ValidationError):
        Thought()

    chunks = [
        Thought(delta="Analyzing "),
        Thought(delta="sales "),
        Thought(delta="trends."),
    ]
    assert accumulate_thoughts(chunks) == "Analyzing sales trends."
    assert accumulate_thoughts([*chunks, Thought(full="Final summary.")]) == (
        "Final summary."
    )

    evt = ThoughtEvent(
        id=new_event_id(),
        task_id=new_task_id(),
        seq=1,
        ts=utc_now(),
        payload=chunks[0],
    )
    assert ThoughtEvent.model_validate_json(evt.model_dump_json()) == evt


def test_plan_updated_and_subagent_events_round_trip() -> None:
    """PlanUpdated validates Plan invariant; SubagentStarted/Finished serialize."""
    tid = new_task_id()
    ts = utc_now()
    plan_evt = PlanUpdatedEvent(
        id=new_event_id(),
        task_id=tid,
        seq=2,
        ts=ts,
        payload=PlanUpdated(
            plan=Plan(items=[TodoItem(id="1", text="Step 1", status=TodoStatus.done)])
        ),
    )
    assert PlanUpdatedEvent.model_validate_json(plan_evt.model_dump_json()) == plan_evt

    with pytest.raises(ValidationError):
        PlanUpdated(
            plan=Plan(
                items=[
                    TodoItem(id="1", text="A", status=TodoStatus.in_progress),
                    TodoItem(id="2", text="B", status=TodoStatus.in_progress),
                ]
            )
        )

    sub_start = SubagentStartedEvent(
        id=new_event_id(),
        task_id=tid,
        seq=3,
        ts=ts,
        payload=SubagentStarted(
            subagent_id="sa_1", role="researcher", instruction="Go"
        ),
    )
    sub_done = SubagentFinishedEvent(
        id=new_event_id(),
        task_id=tid,
        seq=4,
        ts=ts,
        payload=SubagentFinished(
            subagent_id="sa_1", role="researcher", summary="Done", ok=True
        ),
    )
    assert SubagentStartedEvent.model_validate_json(sub_start.model_dump_json()) == (
        sub_start
    )
    assert SubagentFinishedEvent.model_validate_json(sub_done.model_dump_json()) == (
        sub_done
    )
