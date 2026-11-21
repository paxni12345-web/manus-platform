"""Unit tests for JSON and Markdown memory export."""

from __future__ import annotations

import json

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.memory import MemoryItem, MemoryKind, MemoryScope
from packages.memory.user_memory.export import (
    export_memories_json,
    export_memories_markdown,
)


def test_export_memories_json_and_markdown() -> None:
    item = MemoryItem(
        id=new_ulid(),
        scope=MemoryScope.user,
        kind=MemoryKind.fact,
        text="Lives in Bangkok",
        source="chat",
        created_at=utc_now(),
    )
    raw_json = export_memories_json([item])
    parsed = json.loads(raw_json)
    assert parsed[0]["text"] == "Lives in Bangkok"

    md = export_memories_markdown([item])
    assert "Lives in Bangkok" in md
    assert export_memories_markdown([]).startswith("# Memory Export")
