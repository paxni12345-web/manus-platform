"""Unit tests for user-stated memory extractor (ignores AI inferences)."""

from __future__ import annotations

from packages.contracts.memory import MemoryKind
from packages.memory.user_memory.extractor import (
    ConversationTurn,
    extract_user_stated_facts,
)


def test_extract_user_stated_facts_ignores_assistant_turns() -> None:
    turns = [
        ConversationTurn(role="assistant", text="I prefer Python and my name is Bot."),
        ConversationTurn(role="user", text="Please always reply in Thai."),
        ConversationTurn(role="user", text="My name is Somchai."),
    ]
    items = extract_user_stated_facts(turns)
    assert len(items) == 2
    assert items[0].kind == MemoryKind.preference
    assert items[1].kind == MemoryKind.fact
