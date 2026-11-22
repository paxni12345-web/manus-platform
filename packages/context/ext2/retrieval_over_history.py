"""Retrieval over history: recalls relevant compacted events back into context."""

from __future__ import annotations

from packages.context.ext2.strategies.base import (
    ContextItem,
    ContextState,
    estimate_tokens,
)
from packages.context.ext2.tiers.episodic_log import EpisodicEvent, EpisodicLog


class HistoryRetriever:
    """Searches archived episodic history and injects relevant snippets under a cap."""

    def __init__(self, log: EpisodicLog) -> None:
        self._log = log

    def retrieve_relevant(
        self,
        query: str,
        *,
        max_tokens: int = 512,
        limit: int = 5,
    ) -> list[EpisodicEvent]:
        """Find matching historical events fitting within max_tokens."""
        candidates = self._log.session_search(query, limit=limit * 2)
        selected: list[EpisodicEvent] = []
        used = 0
        for ev in candidates:
            cost = estimate_tokens(f"[s{ev.step} {ev.actor}] {ev.action}: {ev.summary}")
            if used + cost > max_tokens and selected:
                break
            if used + cost <= max_tokens:
                selected.append(ev)
                used += cost
            if len(selected) >= limit:
                break
        return selected

    def inject_into_state(
        self,
        state: ContextState,
        query: str,
        *,
        max_tokens: int = 512,
        limit: int = 5,
    ) -> ContextState:
        """Inject retrieved historical events as recall ContextItems."""
        events = self.retrieve_relevant(query, max_tokens=max_tokens, limit=limit)
        if not events:
            return state
        existing_ids = {i.item_id for i in state.items}
        added: list[ContextItem] = []
        for ev in events:
            item_id = f"recall:{ev.event_id}"
            if item_id in existing_ids:
                continue
            text = f"[Recalled s{ev.step} {ev.actor}] {ev.action}: {ev.summary}"
            added.append(
                ContextItem(
                    item_id=item_id,
                    role="system",
                    content=text,
                    tokens=estimate_tokens(text),
                    step=ev.step,
                    kind="recall",
                    pinned=False,
                )
            )
        return state.model_copy(update={"items": [*added, *state.items]})
