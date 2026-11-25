"""LINE group/room privacy policy: respond only on mention/command, drop rest."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from packages.channels.messages import InboundMessage


@dataclass(frozen=True, slots=True)
class GroupPolicyDecision:
    """Decision on whether to process or discard a LINE group/room message."""

    should_process: bool
    should_store: bool
    stripped_text: str
    reason: str


def evaluate_group_message(
    message: InboundMessage,
    *,
    command_prefixes: Sequence[str] = ("/", "!"),
    bot_names: Sequence[str] = ("@manus", "@bot"),
) -> GroupPolicyDecision:
    """Enforce group/room privacy: process/store only on mention or command."""
    if not message.is_group:
        return GroupPolicyDecision(
            should_process=True,
            should_store=True,
            stripped_text=message.text.strip(),
            reason="direct_message",
        )

    text = message.text.strip()
    if message.is_bot_mentioned:
        cleaned = text
        for name in bot_names:
            if cleaned.lower().startswith(name.lower()):
                cleaned = cleaned[len(name) :].strip()
        return GroupPolicyDecision(
            should_process=True,
            should_store=True,
            stripped_text=cleaned,
            reason="bot_mentioned",
        )

    lowered = text.lower()
    for name in bot_names:
        if lowered.startswith(name.lower()):
            return GroupPolicyDecision(
                should_process=True,
                should_store=True,
                stripped_text=text[len(name) :].strip(),
                reason="explicit_at_mention",
            )

    if any(text.startswith(p) for p in command_prefixes):
        return GroupPolicyDecision(
            should_process=True,
            should_store=True,
            stripped_text=text,
            reason="command_prefix",
        )

    return GroupPolicyDecision(
        should_process=False,
        should_store=False,
        stripped_text="",
        reason="unaddressed_group_chatter_ignored",
    )


__all__ = ["GroupPolicyDecision", "evaluate_group_message"]
