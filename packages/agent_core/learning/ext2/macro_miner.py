"""Browser/GUI action sequence miner proposing macros for repeated patterns.

Callers: learning_worker.
Constraints: Proposes macro only when sequence repeats >= min_occurrences; <= 300 LOC.
"""

from __future__ import annotations

from collections import Counter

from pydantic import BaseModel, ConfigDict, Field

from packages.agent_core.learning.ext2.trace_abstractor import AbstractTrace


class MacroCandidate(BaseModel):
    """Proposed reusable UI/browser macro distilled from repeated actions."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=120)
    actions: list[str] = Field(min_length=2)
    occurrences: int = Field(ge=1)
    source_runs: list[str] = Field(default_factory=list)


def mine_macros(
    traces: list[AbstractTrace],
    *,
    min_occurrences: int = 3,
    window_size: int = 3,
) -> list[MacroCandidate]:
    """Find action subsequences of length `window_size` repeated >= min_occurrences."""
    if min_occurrences < 1 or window_size < 2:
        raise ValueError("min_occurrences >= 1 and window_size >= 2 required")

    counts: Counter[tuple[str, ...]] = Counter()
    runs_by_seq: dict[tuple[str, ...], list[str]] = {}

    for trace in traces:
        actions = [f"{s.tool}:{s.action}" for s in trace.steps]
        if len(actions) < window_size:
            continue
        seen_in_trace: set[tuple[str, ...]] = set()
        for idx in range(len(actions) - window_size + 1):
            seq = tuple(actions[idx : idx + window_size])
            counts[seq] += 1
            if seq not in seen_in_trace:
                runs_by_seq.setdefault(seq, []).append(trace.task_id)
                seen_in_trace.add(seq)

    candidates: list[MacroCandidate] = []
    for seq, occ in counts.items():
        if occ >= min_occurrences:
            label = " -> ".join(part.split(":")[-1] for part in seq)[:120]
            candidates.append(
                MacroCandidate(
                    name=label,
                    actions=list(seq),
                    occurrences=occ,
                    source_runs=runs_by_seq.get(seq, []),
                )
            )
    return sorted(candidates, key=lambda c: (-c.occurrences, c.name))


__all__ = ["MacroCandidate", "mine_macros"]
