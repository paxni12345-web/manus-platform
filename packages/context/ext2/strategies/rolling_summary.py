"""Rolling summary strategy: preserves head, tail, and pinned facts."""

from __future__ import annotations

from packages.context.ext2.strategies.base import (
    CompactionPlan,
    ContextItem,
    ContextState,
    StrategyAction,
    estimate_tokens,
    overhead_tokens,
)


class RollingSummaryStrategy:
    """Summarizes middle history while keeping head, tail, and flagged facts."""

    name: str = "rolling_summary"

    def __init__(
        self,
        *,
        keep_head: int = 1,
        keep_tail: int = 3,
        max_summary_chars: int = 600,
    ) -> None:
        self._keep_head = max(0, keep_head)
        self._keep_tail = max(1, keep_tail)
        self._max_summary_chars = max(120, max_summary_chars)

    def plan(self, state: ContextState, budget: int) -> CompactionPlan:
        """Keep head/tail/pinned items and roll middle items into a concise summary."""
        before = state.total_tokens()
        items = list(state.items)
        if before <= budget or len(items) <= self._keep_head + self._keep_tail:
            return CompactionPlan(
                strategy_name=self.name,
                actions=[],
                resulting_items=items,
                estimated_tokens_before=before,
                estimated_tokens_after=before,
                preserved_facts=list(state.pinned_facts),
                notes="No rolling compaction needed",
            )

        head_end = min(self._keep_head, len(items))
        tail_start = max(head_end, len(items) - self._keep_tail)

        head_items = items[:head_end]
        middle_items = items[head_end:tail_start]
        tail_items = items[tail_start:]

        pinned_middle = [item for item in middle_items if item.pinned]
        compactable = [item for item in middle_items if not item.pinned]

        if not compactable:
            return CompactionPlan(
                strategy_name=self.name,
                actions=[],
                resulting_items=items,
                estimated_tokens_before=before,
                estimated_tokens_after=before,
                preserved_facts=list(state.pinned_facts),
                notes="All middle items are pinned",
            )

        snippets: list[str] = []
        for item in compactable:
            first_line = (
                item.content.strip().splitlines()[0] if item.content.strip() else ""
            )
            snippets.append(f"[s{item.step}:{item.role}] {first_line[:80]}")

        available_chars = self._max_summary_chars
        summary_body = " | ".join(snippets)[:available_chars]
        summary_text = f"[Rolling Summary ({len(compactable)} steps)] {summary_body}"

        # Tighten summary if still above budget
        fixed_tokens = (
            overhead_tokens(state)
            + sum(i.effective_tokens() for i in head_items)
            + sum(i.effective_tokens() for i in pinned_middle)
            + sum(i.effective_tokens() for i in tail_items)
        )
        allowed_summary_tokens = max(24, budget - fixed_tokens)
        max_chars = allowed_summary_tokens * 4
        if len(summary_text) > max_chars:
            summary_text = summary_text[: max(24, max_chars - 3)] + "..."

        summary_item = ContextItem(
            item_id="rolling-summary",
            role="system",
            content=summary_text,
            tokens=estimate_tokens(summary_text),
            step=compactable[-1].step,
            kind="summary",
            pinned=False,
            metadata={"summarized_ids": [i.item_id for i in compactable]},
        )

        resulting = [*head_items, *pinned_middle, summary_item, *tail_items]
        after = overhead_tokens(state) + sum(i.effective_tokens() for i in resulting)
        saved = max(0, before - after)
        action = StrategyAction(
            action_type="summarize",
            target_ids=[i.item_id for i in compactable],
            replacement_text=summary_text,
            saved_tokens=saved,
        )
        return CompactionPlan(
            strategy_name=self.name,
            actions=[action],
            resulting_items=resulting,
            estimated_tokens_before=before,
            estimated_tokens_after=after,
            preserved_facts=list(state.pinned_facts),
            notes=f"Rolled {len(compactable)} middle items into summary",
        )
