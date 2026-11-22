"""Working memory tier: bounded-capacity active task memory."""

from __future__ import annotations

from packages.context.ext2.strategies.base import ContextItem


class WorkingMemory:
    """Fixed-cap working memory that evicts oldest non-pinned items when full."""

    def __init__(self, *, max_tokens: int = 4096, max_items: int = 32) -> None:
        if max_tokens <= 0 or max_items <= 0:
            raise ValueError("max_tokens and max_items must be positive")
        self.max_tokens = max_tokens
        self.max_items = max_items
        self._items: list[ContextItem] = []

    def add(self, item: ContextItem) -> list[ContextItem]:
        """Insert/replace item and evict oldest non-pinned items until within caps."""
        self._items = [i for i in self._items if i.item_id != item.item_id]
        self._items.append(item)
        return self._enforce_caps()

    def _enforce_caps(self) -> list[ContextItem]:
        evicted: list[ContextItem] = []
        while (
            len(self._items) > self.max_items or self.total_tokens() > self.max_tokens
        ):
            victim_idx = next(
                (idx for idx, it in enumerate(self._items) if not it.pinned),
                None,
            )
            if victim_idx is None:
                break
            evicted.append(self._items.pop(victim_idx))
        return evicted

    def items(self) -> list[ContextItem]:
        """Return current working memory items."""
        return list(self._items)

    def total_tokens(self) -> int:
        """Return sum of effective tokens in working memory."""
        return sum(i.effective_tokens() for i in self._items)

    def clear(self) -> None:
        """Reset working memory."""
        self._items.clear()
