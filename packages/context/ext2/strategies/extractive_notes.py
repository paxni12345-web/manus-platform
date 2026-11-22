"""Extractive notes strategy: preserves exact numbers, names, and decisions."""

from __future__ import annotations

import re

from packages.context.ext2.strategies.base import (
    CompactionPlan,
    ContextItem,
    ContextState,
    StrategyAction,
    estimate_tokens,
)

_NUMBER_RE = re.compile(r"\b\d+(?:[.,]\d+)?%?\b")
_DECISION_RE = re.compile(
    r"\b(?:decided|decision|constraint|must|never|deadline|budget|target|error)\b",
    re.IGNORECASE,
)


def extract_key_clauses(text: str) -> list[str]:
    """Extract clauses containing numbers, paths, or decision keywords."""
    clauses: list[str] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if _NUMBER_RE.search(line) or _DECISION_RE.search(line) or "/" in line:
            clauses.append(line)
    if not clauses and text.strip():
        clauses.append(text.strip().splitlines()[0][:120])
    return clauses


class ExtractiveNotesStrategy:
    """Replaces verbose prose turns with exact extracted bullet points."""

    name: str = "extractive_notes"

    def __init__(self, *, keep_recent: int = 2) -> None:
        self._keep_recent = max(0, keep_recent)

    def plan(self, state: ContextState, budget: int) -> CompactionPlan:
        """Extract exact numbers, names, and decisions from older verbose items."""
        before = state.total_tokens()
        items = list(state.items)
        if before <= budget or len(items) <= self._keep_recent:
            return CompactionPlan(
                strategy_name=self.name,
                actions=[],
                resulting_items=items,
                estimated_tokens_before=before,
                estimated_tokens_after=before,
                preserved_facts=list(state.pinned_facts),
                notes="Already within budget",
            )

        cutoff = len(items) - self._keep_recent
        actions: list[StrategyAction] = []
        current_tokens = before

        for idx in range(cutoff):
            if current_tokens <= budget:
                break
            item = items[idx]
            if item.pinned or item.kind == "summary":
                continue
            clauses = extract_key_clauses(item.content)
            extracted = "; ".join(dict.fromkeys(clauses))
            if not extracted:
                continue
            new_text = f"[note s{item.step}] {extracted}"
            new_tokens = estimate_tokens(new_text)
            old_tokens = item.effective_tokens()
            if new_tokens >= old_tokens:
                continue

            saved = old_tokens - new_tokens
            items[idx] = ContextItem(
                item_id=item.item_id,
                role=item.role,
                content=new_text,
                tokens=new_tokens,
                step=item.step,
                kind="note",
                pinned=item.pinned,
                metadata={**item.metadata, "extracted": True},
            )
            current_tokens -= saved
            actions.append(
                StrategyAction(
                    action_type="extract",
                    target_ids=[item.item_id],
                    replacement_text=new_text,
                    saved_tokens=saved,
                )
            )

        return CompactionPlan(
            strategy_name=self.name,
            actions=actions,
            resulting_items=items,
            estimated_tokens_before=before,
            estimated_tokens_after=max(0, current_tokens),
            preserved_facts=list(state.pinned_facts),
            notes=f"Extracted notes from {len(actions)} item(s)",
        )
