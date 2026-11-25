"""Unit tests for AiCallDisclosurePolicy."""

from __future__ import annotations

import pytest

from packages.contracts.realtime import CallDirection, CallRecord
from packages.realtime.telephony.compliance import AiCallDisclosurePolicy


def test_every_call_requires_ai_disclosure() -> None:
    policy = AiCallDisclosurePolicy()
    script_th = policy.build_disclosure_script(lang="th")
    assert "AI" in script_th

    unannounced = CallRecord(
        direction=CallDirection.outbound,
        from_ref="+6620000000",
        to_ref="+66811111111",
        ai_announced=False,
    )
    with pytest.raises(PermissionError):
        policy.ensure_disclosed(unannounced)

    announced = policy.mark_announced(unannounced)
    policy.ensure_disclosed(announced)
