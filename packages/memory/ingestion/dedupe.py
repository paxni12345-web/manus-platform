"""Content and chunk-level SHA-256 deduplication helpers.

Callers: IngestionPipeline and unit tests.
Constraints: Preserves original chunk ordering when removing duplicates.
"""

from __future__ import annotations

import hashlib

from packages.memory.chunking.base import TextChunk


def compute_content_hash(data: bytes | str) -> str:
    """Return canonical lowercase SHA-256 hex digest of bytes or UTF-8 string."""
    raw = data.encode("utf-8") if isinstance(data, str) else data
    return hashlib.sha256(raw).hexdigest()


def deduplicate_chunks(chunks: list[TextChunk]) -> list[TextChunk]:
    """Remove duplicate chunks by normalized whitespace content hash."""
    seen: set[str] = set()
    unique: list[TextChunk] = []
    for chunk in chunks:
        normalized = " ".join(chunk.text.split())
        digest = compute_content_hash(normalized)
        if digest in seen:
            continue
        seen.add(digest)
        unique.append(
            TextChunk(
                ordinal=len(unique),
                text=chunk.text,
                metadata=dict(chunk.metadata),
            )
        )
    return unique


__all__ = ["compute_content_hash", "deduplicate_chunks"]
