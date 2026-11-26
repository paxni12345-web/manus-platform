"""Unit tests for support refund/credit workflow with per-agent caps."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.contracts.errors import AppError
from packages.support_tools.refund_tools import (
    AdjustmentKind,
    AdjustmentStatus,
    SupportRefundService,
)


def test_above_cap_requires_distinct_second_approver() -> None:
    svc = SupportRefundService(per_agent_cap=Decimal("50.00"))

    small = svc.request_adjustment(
        kind=AdjustmentKind.goodwill_credit,
        target_owner="u-1",
        amount=Decimal("25.00"),
        reason="Minor delay",
        ticket_id="SUP-1",
        requested_by="agent-a",
    )
    assert small.status == AdjustmentStatus.approved

    large = svc.request_adjustment(
        kind=AdjustmentKind.refund,
        target_owner="u-1",
        amount=Decimal("150.00"),
        reason="Major outage",
        ticket_id="SUP-2",
        requested_by="agent-a",
    )
    assert large.status == AdjustmentStatus.pending_approval

    with pytest.raises(AppError):
        svc.approve_adjustment(large.adjustment_id, approver_id="agent-a")

    approved = svc.approve_adjustment(large.adjustment_id, approver_id="lead-b")
    assert approved.status == AdjustmentStatus.approved
    assert approved.approved_by == "lead-b"
