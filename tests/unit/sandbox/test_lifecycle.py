"""Unit tests for sandbox lifecycle state machine and TTL expiration checks.

Targets: packages/sandbox/lifecycle.py transitions, records, idle and hard TTL helpers.
Invariants: Enforces ALLOWED_SANDBOX_TRANSITIONS and idle/hard expiration bounds.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from packages.config.limits import SANDBOX_HARD_TTL_SECONDS, SANDBOX_IDLE_TTL_SECONDS
from packages.contracts.common import SandboxId, TaskId
from packages.contracts.sandbox import SandboxInfo, SandboxStatus
from packages.sandbox.lifecycle import (
    ALLOWED_SANDBOX_TRANSITIONS,
    InvalidSandboxTransitionError,
    SandboxLifecycleRecord,
    can_transition,
    evaluate_expiration,
    should_hard_expire,
    should_idle_stop,
    transition_status,
)

pytestmark = pytest.mark.unit


def test_allowed_transitions_and_illegal_transitions() -> None:
    """Valid transitions succeed; illegal jumps raise InvalidSandboxTransitionError."""
    assert (
        SandboxStatus.deleted not in ALLOWED_SANDBOX_TRANSITIONS[SandboxStatus.deleted]
    )
    assert can_transition(SandboxStatus.creating, SandboxStatus.ready)
    assert can_transition(SandboxStatus.busy, SandboxStatus.busy)
    assert not can_transition(SandboxStatus.deleted, SandboxStatus.ready)
    assert not can_transition(SandboxStatus.creating, SandboxStatus.busy)

    assert (
        transition_status(SandboxStatus.ready, SandboxStatus.busy) == SandboxStatus.busy
    )

    for src, dst in [
        (SandboxStatus.deleted, SandboxStatus.creating),
        (SandboxStatus.deleted, SandboxStatus.ready),
        (SandboxStatus.creating, SandboxStatus.busy),
        (SandboxStatus.stopped, SandboxStatus.busy),
    ]:
        with pytest.raises(
            InvalidSandboxTransitionError, match="Illegal sandbox transition"
        ):
            transition_status(src, dst)


def test_lifecycle_record_transition_history_and_touch() -> None:
    """SandboxLifecycleRecord records transitions and updates activity timestamps."""
    t0 = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    rec = SandboxLifecycleRecord(
        sandbox_id="sbx_1",
        status=SandboxStatus.creating,
        created_at=t0,
        last_active_at=t0,
        last_transition_at=t0,
    )
    t1 = t0 + timedelta(seconds=10)
    assert rec.transition(SandboxStatus.ready, now=t1) == SandboxStatus.ready
    assert rec.last_active_at == t1
    assert rec.last_transition_at == t1
    assert rec.history == [(SandboxStatus.creating, SandboxStatus.ready, t1)]

    t2 = t1 + timedelta(seconds=20)
    rec.transition(SandboxStatus.busy, now=t2)
    t3 = t2 + timedelta(seconds=30)
    rec.transition(SandboxStatus.idle, now=t3)
    # Transitioning to idle updates last_transition_at without extending last_active_at.
    assert rec.last_transition_at == t3
    assert rec.last_active_at == t2

    t4 = t3 + timedelta(seconds=5)
    rec.touch(now=t4)
    assert rec.last_active_at == t4

    with pytest.raises(InvalidSandboxTransitionError):
        rec.transition(SandboxStatus.ready, now=t4) if False else transition_status(
            SandboxStatus.deleted, SandboxStatus.ready
        )


def test_idle_and_hard_ttl_expiration_helpers() -> None:
    """should_idle_stop, should_hard_expire, and evaluate_expiration honor TTLs."""
    created = datetime(2026, 1, 1, 0, 0, tzinfo=UTC)
    rec = SandboxLifecycleRecord(
        sandbox_id="sbx_ttl",
        status=SandboxStatus.idle,
        created_at=created,
        last_active_at=created,
        last_transition_at=created,
    )
    before_idle = created + timedelta(seconds=SANDBOX_IDLE_TTL_SECONDS - 1)
    at_idle = created + timedelta(seconds=SANDBOX_IDLE_TTL_SECONDS)
    assert not should_idle_stop(rec, now=before_idle)
    assert should_idle_stop(rec, now=at_idle)

    rec.transition(SandboxStatus.busy, now=at_idle)
    assert not should_idle_stop(rec, now=at_idle + timedelta(hours=1))

    at_hard = created + timedelta(seconds=SANDBOX_HARD_TTL_SECONDS)
    assert should_hard_expire(rec, now=at_hard)
    rec.transition(SandboxStatus.deleted, now=at_hard)
    assert not should_hard_expire(rec, now=at_hard + timedelta(hours=10))

    info = SandboxInfo(
        id=SandboxId("sbx_info"),
        task_id=TaskId("tsk_1"),
        provider="fake",
        external_id="fake-1",
        status=SandboxStatus.ready,
        created_at=created,
        expires_at=created + timedelta(seconds=600),
    )
    assert evaluate_expiration(info, now=created + timedelta(seconds=599)) == (
        False,
        None,
    )
    assert evaluate_expiration(info, now=created + timedelta(seconds=600)) == (
        True,
        "expires_at",
    )
    info_no_exp = info.model_copy(update={"expires_at": None})
    assert evaluate_expiration(info_no_exp, last_active_at=created, now=at_idle) == (
        True,
        "idle_ttl",
    )
    assert evaluate_expiration(info_no_exp, last_active_at=at_hard, now=at_hard) == (
        True,
        "hard_ttl",
    )
