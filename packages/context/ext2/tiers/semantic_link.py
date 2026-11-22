"""Semantic link tier: permission-filtered long-term memory retrieval."""

from __future__ import annotations

from pydantic import BaseModel, Field


class MemoryEntry(BaseModel):
    """Long-term memory record tagged with a category for access control."""

    memory_id: str = Field(min_length=1)
    category: str = Field(min_length=1)
    content: str = Field(min_length=1)
    tags: list[str] = Field(default_factory=list)


class SemanticLink:
    """Retrieves long-term memory strictly within user-allowed categories."""

    def __init__(
        self,
        *,
        forbidden_categories: set[str] | None = None,
    ) -> None:
        self._entries: list[MemoryEntry] = []
        self._forbidden = set(forbidden_categories or set())

    def add_entry(self, entry: MemoryEntry) -> None:
        """Store a long-term memory entry."""
        self._entries.append(entry)

    def retrieve(
        self,
        query: str,
        *,
        allowed_categories: set[str],
        limit: int = 5,
    ) -> list[MemoryEntry]:
        """Return matching memories only from allowed (and non-forbidden) categories."""
        terms = [t.lower() for t in query.split() if t.strip()]
        results: list[tuple[int, MemoryEntry]] = []
        for entry in self._entries:
            if entry.category in self._forbidden:
                continue
            if entry.category not in allowed_categories:
                continue
            haystack = " ".join([entry.content, *entry.tags]).lower()
            hits = sum(1 for t in terms if t in haystack) if terms else 1
            if hits > 0:
                results.append((hits, entry))
        results.sort(key=lambda pair: -pair[0])
        return [entry for _, entry in results[: max(1, limit)]]
