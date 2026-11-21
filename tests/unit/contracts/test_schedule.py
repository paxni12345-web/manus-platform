"""Unit tests for Schedule, Trigger, and JobRun contracts.

Target: packages/contracts/schedule.py.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from packages.contracts.common import new_task_id, new_ulid, utc_now
from packages.contracts.schedule import (
    JobRun,
    JobRunStatus,
    MisfirePolicy,
    Schedule,
    ScheduleKind,
    Trigger,
    TriggerType,
)


def test_schedule_valid_cron_and_iana_timezone() -> None:
    """Valid 5-field cron and IANA timezone succeed."""
    sched = Schedule(
        id=new_ulid(),
        owner_id=new_ulid(),
        prompt="Summarize daily news",
        kind=ScheduleKind.cron,
        expr="0 9 * * 1-5",
        timezone="Asia/Bangkok",
        misfire_policy=MisfirePolicy.run_once,
    )
    assert sched.timezone == "Asia/Bangkok"
    assert sched.expr == "0 9 * * 1-5"


def test_schedule_rejects_invalid_timezone_or_malformed_cron() -> None:
    """Invalid IANA timezone or malformed cron expression raises ValidationError."""
    with pytest.raises(ValidationError, match="timezone"):
        Schedule(
            id=new_ulid(),
            owner_id=new_ulid(),
            prompt="Run",
            kind=ScheduleKind.cron,
            expr="0 9 * * *",
            timezone="Mars/Olympus",
        )

    for bad_cron in ["* * *", "0 9 * * * *", "bad cron expr 1 2"]:
        with pytest.raises(ValidationError):
            Schedule(
                id=new_ulid(),
                owner_id=new_ulid(),
                prompt="Run",
                kind=ScheduleKind.cron,
                expr=bad_cron,
            )

    with pytest.raises(ValidationError, match="prompt or template_id"):
        Schedule(
            id=new_ulid(),
            owner_id=new_ulid(),
            kind=ScheduleKind.interval,
            expr="60s",
        )


def test_trigger_and_job_run() -> None:
    """Trigger and JobRun serialize cleanly."""
    trig = Trigger(
        id=new_ulid(),
        owner_id=new_ulid(),
        type=TriggerType.webhook,
        filter={"event": "push"},
        prompt_template="Handle push {{ref}}",
    )
    assert trig.enabled is True

    run = JobRun(
        id=new_ulid(),
        schedule_id=new_ulid(),
        task_id=new_task_id(),
        fired_at=utc_now(),
        status=JobRunStatus.done,
    )
    assert run.status == JobRunStatus.done
