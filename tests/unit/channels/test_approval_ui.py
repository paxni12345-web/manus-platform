"""Unit tests for ChannelApprovalManager user-bound one-time tokens."""

from __future__ import annotations

import pytest

from packages.channels.approval_ui import ChannelApprovalManager
from packages.contracts.channels import ChannelKind
from packages.contracts.errors import AppError


def test_approval_ui_prevents_other_user_from_approving() -> None:
    mgr = ChannelApprovalManager(ttl_seconds=120)
    msg, token = mgr.create_prompt(
        channel=ChannelKind.line_oa,
        thread="U1",
        approval_id="apr_1",
        user_id="usr_owner",
        summary="Allow deploy?",
        now_ts=100.0,
    )
    assert len(msg.actions) == 2

    # Another user cannot approve
    with pytest.raises(AppError):
        mgr.resolve_decision(
            token=token,
            acting_user_id="usr_attacker",
            decision="approve",
            now_ts=110.0,
        )

    # Owner can approve once
    apr_id, approved = mgr.resolve_decision(
        token=token,
        acting_user_id="usr_owner",
        decision="approve",
        now_ts=115.0,
    )
    assert apr_id == "apr_1"
    assert approved is True

    # Replay fails
    with pytest.raises(AppError):
        mgr.resolve_decision(
            token=token,
            acting_user_id="usr_owner",
            decision="approve",
            now_ts=116.0,
        )
