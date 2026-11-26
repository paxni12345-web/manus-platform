"""Unit tests for cohort feature flags and timed kill switches."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from packages.support_tools.feature_flag_ops import FeatureFlagOpsService


def test_kill_switch_takes_effect_at_declared_time_with_audit() -> None:
    svc = FeatureFlagOpsService()
    t0 = datetime(2026, 6, 1, 10, 0, tzinfo=UTC)
    effective = t0 + timedelta(minutes=15)

    svc.set_flag(
        "browser_autopilot",
        cohort="free_tier",
        enabled=False,
        actor_id="ops-1",
        reason="Mitigate sandbox saturation",
        effective_at=effective,
        now=t0,
    )
    assert svc.is_enabled("browser_autopilot", cohort="free_tier", now=t0) is True
    assert (
        svc.is_enabled(
            "browser_autopilot",
            cohort="free_tier",
            now=effective + timedelta(seconds=1),
        )
        is False
    )
    assert len(svc.audit_log) == 1
    assert svc.audit_log[0].reason == "Mitigate sandbox saturation"
