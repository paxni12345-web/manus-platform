"""Group room policy evaluator (mention-only, allowlist, or disabled).

Callers: Gateway before creating/continuing a task.
Constraints: Group messages without bot mention are ignored under mention_only.
"""

from __future__ import annotations

from dataclasses import dataclass

from packages.channels.messages import InboundMessage
from packages.contracts.channels import GroupPolicyMode


@dataclass(frozen=True, slots=True)
class GroupPolicyResult:
    """Decision whether an inbound message in a group room should be processed."""

    allowed: bool
    reason: str = ""


def evaluate_group_policy(
    message: InboundMessage,
    *,
    mode: GroupPolicyMode,
    allowed_users: list[str] | None = None,
) -> GroupPolicyResult:
    """Evaluate whether a group message should trigger agent processing."""
    if not message.is_group:
        return GroupPolicyResult(allowed=True, reason="direct_message")

    if mode is GroupPolicyMode.disabled:
        return GroupPolicyResult(allowed=False, reason="group_disabled")

    if allowed_users is not None and len(allowed_users) > 0:
        if message.external_user not in allowed_users:
            return GroupPolicyResult(allowed=False, reason="sender_not_allowlisted")

    if mode is GroupPolicyMode.mention_only and not message.is_bot_mentioned:
        return GroupPolicyResult(allowed=False, reason="bot_not_mentioned")

    return GroupPolicyResult(allowed=True, reason="allowed")


__all__ = ["GroupPolicyResult", "evaluate_group_policy"]
