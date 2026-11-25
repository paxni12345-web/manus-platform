"""Unit tests for OutboundCallPolicy."""

from __future__ import annotations

from datetime import datetime, time

import pytest

from packages.realtime.telephony.outbound_policy import (
    OutboundCallPolicy,
    OutboundPolicyConfig,
)


def test_outbound_policy_blocks_quiet_hours_dnc_and_cap() -> None:
    policy = OutboundCallPolicy(
        OutboundPolicyConfig(
            quiet_start=time(20, 0),
            quiet_end=time(8, 0),
            daily_cap=1,
            dnc_numbers=frozenset({"+66899999999"}),
        )
    )
    day_dt = datetime(2026, 11, 25, 10, 0)
    night_dt = datetime(2026, 11, 25, 22, 0)

    # Unapproved campaign blocked
    with pytest.raises(PermissionError, match="campaign_not_approved"):
        policy.authorize_and_count(
            to_number="+66811111111", campaign_id="camp-1", local_dt=day_dt
        )

    policy.approve_campaign("camp-1")

    # DNC blocked
    with pytest.raises(PermissionError, match="dnc_listed"):
        policy.authorize_and_count(
            to_number="+66899999999", campaign_id="camp-1", local_dt=day_dt
        )

    # Quiet hours blocked
    with pytest.raises(PermissionError, match="quiet_hours"):
        policy.authorize_and_count(
            to_number="+66811111111", campaign_id="camp-1", local_dt=night_dt
        )

    # First valid call allowed, second hits daily cap
    policy.authorize_and_count(
        to_number="+66811111111", campaign_id="camp-1", local_dt=day_dt
    )
    with pytest.raises(PermissionError, match="daily_cap_exceeded"):
        policy.authorize_and_count(
            to_number="+66822222222", campaign_id="camp-1", local_dt=day_dt
        )
