"""Security tests: channel IDOR (cross-user approval & link-code hijacking).

Target: ChannelApprovalManager, IdentityLinker.
Constraints: Pure offline; <= 100 LOC.
"""

from __future__ import annotations

import pytest

from packages.channels.approval_ui import ChannelApprovalManager
from packages.channels.identity_linking import IdentityLinker
from packages.contracts.channels import ChannelKind
from packages.contracts.errors import AppError, ErrorCode


def test_channel_approval_blocks_other_user_and_replay() -> None:
    """User B cannot approve User A's challenge; token is single-use."""
    mgr = ChannelApprovalManager(ttl_seconds=300)
    _, token = mgr.create_prompt(
        channel=ChannelKind.line_oa,
        thread="th-1",
        approval_id="apr-1",
        user_id="user-a",
        summary="Confirm wire transfer?",
        now_ts=10.0,
    )

    with pytest.raises(AppError) as exc_info:
        mgr.resolve_decision(
            token=token, acting_user_id="user-b", decision="approve", now_ts=15.0
        )
    assert exc_info.value.code == ErrorCode.AUTH_FORBIDDEN

    aid, approved = mgr.resolve_decision(
        token=token, acting_user_id="user-a", decision="approve", now_ts=20.0
    )
    assert (aid, approved) == ("apr-1", True)

    with pytest.raises(AppError) as replay_exc:
        mgr.resolve_decision(
            token=token, acting_user_id="user-a", decision="approve", now_ts=25.0
        )
    assert replay_exc.value.code == ErrorCode.INVALID_TRANSITION


def test_identity_link_code_is_single_use() -> None:
    """One-time link code cannot be redeemed a second time by another channel user."""
    linker = IdentityLinker()
    challenge = linker.issue_code(user_id="user-a", channel=ChannelKind.telegram)
    linked = linker.redeem_code(
        code=challenge.code,
        channel=ChannelKind.telegram,
        external_user="tg-a",
    )
    assert linked.user_id == "user-a"

    with pytest.raises(AppError):
        linker.redeem_code(
            code=challenge.code,
            channel=ChannelKind.telegram,
            external_user="tg-attacker",
        )
