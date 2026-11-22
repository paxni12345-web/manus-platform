"""Unit tests for group room policy."""

from __future__ import annotations

from packages.channels.group_policy import evaluate_group_policy
from packages.channels.messages import InboundMessage
from packages.contracts.channels import ChannelKind, GroupPolicyMode


def test_group_policy_ignores_unmentioned_messages() -> None:
    unmentioned = InboundMessage(
        event_id="g1",
        channel=ChannelKind.line_oa,
        external_user="U1",
        thread="C_group",
        text="casual chat",
        is_group=True,
        is_bot_mentioned=False,
    )
    res = evaluate_group_policy(unmentioned, mode=GroupPolicyMode.mention_only)
    assert res.allowed is False
    assert res.reason == "bot_not_mentioned"

    mentioned = unmentioned.model_copy(update={"is_bot_mentioned": True})
    assert (
        evaluate_group_policy(mentioned, mode=GroupPolicyMode.mention_only).allowed
        is True
    )
