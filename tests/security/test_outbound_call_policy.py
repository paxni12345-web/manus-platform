"""Security test: outbound calls enforce approval, DNC, quiet hours, and cap."""

from __future__ import annotations

from datetime import datetime, time

import pytest

from packages.realtime.telephony.outbound_policy import (
    OutboundCallPolicy,
    OutboundPolicyConfig,
)


@pytest.mark.security
def test_outbound_call_policy_blocks_unapproved_dnc_quiet_hours_and_cap() -> None:
    """Rule #17: unapproved campaigns, DNC numbers, quiet hours, and caps block."""
    cfg = OutboundPolicyConfig(
        quiet_start=time(20, 0),
        quiet_end=time(8, 0),
        daily_cap=2,
        dnc_numbers=frozenset({"+66811112222"}),
    )
    policy = OutboundCallPolicy(cfg)
    daytime = datetime(2026, 11, 26, 14, 0)
    nighttime = datetime(2026, 11, 26, 22, 30)

    ok, reason = policy.check_allowed(
        to_number="+66899990000", campaign_id="camp-1", local_dt=daytime
    )
    assert (ok, reason) == (False, "campaign_not_approved")

    policy.approve_campaign("camp-1")

    with pytest.raises(PermissionError, match="dnc_listed"):
        policy.authorize_and_count(
            to_number="+66811112222", campaign_id="camp-1", local_dt=daytime
        )

    with pytest.raises(PermissionError, match="quiet_hours"):
        policy.authorize_and_count(
            to_number="+66899990000", campaign_id="camp-1", local_dt=nighttime
        )

    policy.authorize_and_count(
        to_number="+66899990001", campaign_id="camp-1", local_dt=daytime
    )
    policy.authorize_and_count(
        to_number="+66899990002", campaign_id="camp-1", local_dt=daytime
    )
    with pytest.raises(PermissionError, match="daily_cap_exceeded"):
        policy.authorize_and_count(
            to_number="+66899990003", campaign_id="camp-1", local_dt=daytime
        )
