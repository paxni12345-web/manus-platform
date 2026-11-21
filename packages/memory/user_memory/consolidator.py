"""Latest-wins conflict resolution for user memory facts and preferences.

Callers: MemoryService and unit tests.
Constraints: Keeps most recent item per normalized topic/key; preserves order.
"""

from __future__ import annotations

from packages.contracts.memory import MemoryItem


def _topic_key(item: MemoryItem) -> str:
    prefix = item.text.split(":", 1)[0].strip().lower() if ":" in item.text else ""
    if prefix:
        return f"{item.scope.value}:{item.kind.value}:{prefix}"
    words = " ".join(item.text.lower().split()[:4])
    return f"{item.scope.value}:{item.kind.value}:{words}"


def consolidate_memories(items: list[MemoryItem]) -> list[MemoryItem]:
    """Resolve conflicting memory items using latest-wins by created_at."""
    latest: dict[str, MemoryItem] = {}
    for item in items:
        key = _topic_key(item)
        existing = latest.get(key)
        if existing is None or item.created_at >= existing.created_at:
            latest[key] = item
    return sorted(latest.values(), key=lambda m: m.created_at)


__all__ = ["consolidate_memories"]
