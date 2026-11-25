"""Unit tests for session lifetime, idle timeout, and device limits."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from packages.contracts.enterprise import SessionPolicy
from packages.enterprise.sessions import (
    DevicePosture,
    DeviceTrustError,
    DeviceTrustEvaluator,
    SessionPolicyEnforcer,
    SessionTerminationError,
    TrustLevel,
)


def test_session_terminated_on_idle_timeout_and_max_age() -> None:
    policy = SessionPolicy(
        org_id="org-1",
        max_age_minutes=60,
        idle_timeout_minutes=15,
        max_concurrent_devices=2,
    )
    enforcer = SessionPolicyEnforcer()
    t0 = datetime(2026, 5, 1, 10, 0, tzinfo=UTC)
    enforcer.create_session(policy, "s1", "u1", "dev-1", now=t0)

    active = enforcer.validate_session(policy, "s1", now=t0 + timedelta(minutes=10))
    assert active.revoked is False

    with pytest.raises(SessionTerminationError, match="idle_timeout_minutes"):
        enforcer.validate_session(policy, "s1", now=t0 + timedelta(minutes=30))

    enforcer.create_session(policy, "s2", "u1", "dev-1", now=t0)
    for mins in (10, 22, 34, 46, 55):
        enforcer.validate_session(policy, "s2", now=t0 + timedelta(minutes=mins))
    with pytest.raises(SessionTerminationError, match="max_age_minutes"):
        enforcer.validate_session(policy, "s2", now=t0 + timedelta(minutes=61))


def test_concurrent_device_limit_enforced() -> None:
    policy = SessionPolicy(org_id="org-1", max_concurrent_devices=2)
    enforcer = SessionPolicyEnforcer()
    t0 = datetime(2026, 5, 1, 10, 0, tzinfo=UTC)
    enforcer.create_session(policy, "s1", "u1", "dev-1", now=t0)
    enforcer.create_session(policy, "s2", "u1", "dev-2", now=t0)

    with pytest.raises(SessionTerminationError, match="Concurrent device limit"):
        enforcer.create_session(policy, "s3", "u1", "dev-3", now=t0)

    enforcer.create_session(policy, "s3", "u1", "dev-3", evict_oldest=True, now=t0)
    s1 = enforcer.get_session("s1")
    assert s1 is not None and s1.revoked is True


def test_device_trust_evaluator() -> None:
    evaluator = DeviceTrustEvaluator()
    managed = DevicePosture(
        device_id="d1",
        os_family="macOS",
        is_managed=True,
        disk_encrypted=True,
        os_up_to_date=True,
        edr_active=True,
    )
    assert evaluator.require_trust(managed, TrustLevel.managed) == TrustLevel.managed

    unmanaged = DevicePosture(device_id="d2", os_family="linux")
    with pytest.raises(DeviceTrustError):
        evaluator.require_trust(unmanaged, TrustLevel.high)
