"""Detect and quarantine poisoned instructions inside retrieved memories.

Callers: MemoryService, HybridRetriever callers, and unit tests.
Constraints: Delegates to packages.security.injection_detector.detect_prompt_injection.
"""

from __future__ import annotations

from dataclasses import dataclass

from packages.contracts.memory import RetrievedChunk
from packages.security.injection_detector import detect_prompt_injection


@dataclass(frozen=True, slots=True)
class GuardedMemoryResult:
    """Filtered retrieved chunks alongside count of quarantined poisoned chunks."""

    safe_chunks: list[RetrievedChunk]
    blocked_count: int


def guard_retrieved_memories(
    chunks: list[RetrievedChunk], *, threshold: float = 0.50
) -> GuardedMemoryResult:
    """Scan retrieved memory chunks and drop any flagged as prompt injections."""
    safe: list[RetrievedChunk] = []
    blocked = 0
    for chunk in chunks:
        scan = detect_prompt_injection(chunk.text, threshold=threshold)
        if scan.flagged:
            blocked += 1
            continue
        safe.append(chunk)
    return GuardedMemoryResult(safe_chunks=safe, blocked_count=blocked)


__all__ = ["GuardedMemoryResult", "guard_retrieved_memories"]
