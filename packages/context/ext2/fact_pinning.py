"""Fact pinning: protects critical user constraints, prohibitions, and numbers."""

from __future__ import annotations

from pydantic import BaseModel, Field

from packages.context.ext2.strategies.base import (
    ContextItem,
    ContextState,
    estimate_tokens,
)


class PinnedFact(BaseModel):
    """Immutable constraint or fact that must survive all compaction rounds."""

    fact_id: str = Field(min_length=1)
    text: str = Field(min_length=1)
    category: str = Field(default="constraint", min_length=1)
    source_step: int = Field(default=0, ge=0)


class FactPinningRegistry:
    """Maintains pinned facts and ensures they remain present after compaction."""

    def __init__(self) -> None:
        self._facts: dict[str, PinnedFact] = {}

    def pin(
        self,
        fact_id: str,
        text: str,
        *,
        category: str = "constraint",
        source_step: int = 0,
    ) -> PinnedFact:
        """Register or update a pinned fact."""
        fact = PinnedFact(
            fact_id=fact_id,
            text=text.strip(),
            category=category,
            source_step=source_step,
        )
        self._facts[fact_id] = fact
        return fact

    def unpin(self, fact_id: str) -> bool:
        """Remove a pinned fact by id. Returns True if it existed."""
        return self._facts.pop(fact_id, None) is not None

    def list_facts(self) -> list[PinnedFact]:
        """Return all pinned facts in insertion order."""
        return list(self._facts.values())

    def apply_to_state(self, state: ContextState) -> ContextState:
        """Ensure all pinned facts remain in state.pinned_facts and pinned items."""
        existing_texts = set(state.pinned_facts)
        new_facts = list(state.pinned_facts)
        existing_ids = {item.item_id for item in state.items}
        new_items = list(state.items)

        for fact in self._facts.values():
            if fact.text not in existing_texts:
                new_facts.append(fact.text)
                existing_texts.add(fact.text)
            pin_item_id = f"pin:{fact.fact_id}"
            if pin_item_id not in existing_ids:
                new_items.insert(
                    0,
                    ContextItem(
                        item_id=pin_item_id,
                        role="system",
                        content=f"[PINNED:{fact.category}] {fact.text}",
                        tokens=estimate_tokens(fact.text) + 4,
                        step=fact.source_step,
                        kind="pinned_fact",
                        pinned=True,
                    ),
                )
                existing_ids.add(pin_item_id)

        return state.model_copy(update={"items": new_items, "pinned_facts": new_facts})

    def verify_preserved(self, state: ContextState) -> list[str]:
        """Return list of missing pinned fact IDs (empty means all survived)."""
        corpus = "\n".join(
            [*state.pinned_facts, *(item.content for item in state.items)]
        )
        missing: list[str] = []
        for fact in self._facts.values():
            if fact.text not in corpus:
                missing.append(fact.fact_id)
        return missing
