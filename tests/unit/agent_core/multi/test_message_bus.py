"""Unit tests for packages.agent_core.multi.message_bus."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.agent_core.multi.message_bus import MessageBus, MessageRateLimitError
from packages.contracts.multi import AgentMessageKind


def test_large_message_is_spilled_to_artifact_ref(tmp_path: Path) -> None:
    """Oversized messages are written to a file and replaced by an artifact_ref."""
    bus = MessageBus(max_inline_chars=64, spill_dir=tmp_path)
    big_text = "A" * 500
    msg = bus.send(
        team_id="tm_1",
        sender_id="ag_researcher",
        recipient_id="ag_manager",
        kind=AgentMessageKind.result,
        content=big_text,
    )
    assert msg.artifact_ref is not None
    assert Path(msg.artifact_ref).is_file()
    assert bus.read_spilled(msg.artifact_ref) == big_text
    assert len(msg.content) < len(big_text)


def test_rate_limit_blocks_excessive_messages() -> None:
    """Senders exceeding rate_limit_per_sender raise MessageRateLimitError."""
    bus = MessageBus(rate_limit_per_sender=2)
    bus.send(
        team_id="tm_1",
        sender_id="ag_1",
        recipient_id="ag_2",
        kind=AgentMessageKind.question,
        content="q1",
    )
    bus.send(
        team_id="tm_1",
        sender_id="ag_1",
        recipient_id="ag_2",
        kind=AgentMessageKind.question,
        content="q2",
    )
    with pytest.raises(MessageRateLimitError):
        bus.send(
            team_id="tm_1",
            sender_id="ag_1",
            recipient_id="ag_2",
            kind=AgentMessageKind.question,
            content="q3",
        )
