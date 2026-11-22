"""Hierarchical summary strategy: multi-level folding for very long tasks."""

from __future__ import annotations

from packages.context.ext2.strategies.base import (
    CompactionPlan,
    ContextItem,
    ContextState,
    StrategyAction,
    estimate_tokens,
    overhead_tokens,
)


class HierarchicalSummaryStrategy:
    """Summarizes long histories in layers (steps -> chunks -> task) under budget."""

    name: str = "hierarchical_summary"

    def __init__(self, *, chunk_size: int = 10, keep_tail: int = 4) -> None:
        self._chunk_size = max(2, chunk_size)
        self._keep_tail = max(1, keep_tail)

    def _summarize_chunk(
        self, chunk: list[ContextItem], level: int, idx: int
    ) -> ContextItem:
        steps = [i.step for i in chunk]
        s_min, s_max = min(steps), max(steps)
        highlights = []
        for item in chunk:
            line = item.content.strip().splitlines()[0] if item.content.strip() else ""
            if line:
                highlights.append(line[:60])
        joined = "; ".join(highlights[:5])
        text = f"[L{level} Summary s{s_min}-s{s_max} ({len(chunk)} items)] {joined}"
        return ContextItem(
            item_id=f"hier-l{level}-{idx}",
            role="system",
            content=text,
            tokens=estimate_tokens(text),
            step=s_max,
            kind="summary",
            pinned=False,
            metadata={"level": level, "source_ids": [i.item_id for i in chunk]},
        )

    def plan(self, state: ContextState, budget: int) -> CompactionPlan:
        """Fold older items into hierarchical chunks until total tokens <= budget."""
        before = state.total_tokens()
        items = list(state.items)
        if before <= budget or len(items) <= self._keep_tail:
            return CompactionPlan(
                strategy_name=self.name,
                actions=[],
                resulting_items=items,
                estimated_tokens_before=before,
                estimated_tokens_after=before,
                preserved_facts=list(state.pinned_facts),
                notes="Already within budget",
            )

        tail_start = len(items) - self._keep_tail
        head_pool = items[:tail_start]
        tail_items = items[tail_start:]

        pinned_items = [i for i in head_pool if i.pinned]
        work_pool = [i for i in head_pool if not i.pinned]
        actions: list[StrategyAction] = []
        level = 1

        while work_pool:
            fixed = (
                overhead_tokens(state)
                + sum(i.effective_tokens() for i in pinned_items)
                + sum(i.effective_tokens() for i in tail_items)
            )
            pool_tokens = sum(i.effective_tokens() for i in work_pool)
            if fixed + pool_tokens <= budget:
                break

            next_pool: list[ContextItem] = []
            for idx in range(0, len(work_pool), self._chunk_size):
                chunk = work_pool[idx : idx + self._chunk_size]
                summary_item = self._summarize_chunk(
                    chunk, level, idx // self._chunk_size
                )
                next_pool.append(summary_item)
                actions.append(
                    StrategyAction(
                        action_type="summarize",
                        target_ids=[c.item_id for c in chunk],
                        replacement_text=summary_item.content,
                        saved_tokens=max(
                            0,
                            sum(c.effective_tokens() for c in chunk)
                            - summary_item.effective_tokens(),
                        ),
                    )
                )

            if len(next_pool) == len(work_pool):
                # Collapse to single task summary if chunking cannot fold further
                collapsed = self._summarize_chunk(work_pool, level + 1, 0)
                allowed = max(32, budget - fixed)
                max_chars = allowed * 4
                if len(collapsed.content) > max_chars:
                    trimmed = collapsed.content[: max(20, max_chars - 3)] + "..."
                    collapsed = collapsed.model_copy(
                        update={"content": trimmed, "tokens": estimate_tokens(trimmed)}
                    )
                work_pool = [collapsed]
                break
            work_pool = next_pool
            level += 1

        resulting = [*pinned_items, *work_pool, *tail_items]
        after = overhead_tokens(state) + sum(i.effective_tokens() for i in resulting)
        return CompactionPlan(
            strategy_name=self.name,
            actions=actions,
            resulting_items=resulting,
            estimated_tokens_before=before,
            estimated_tokens_after=after,
            preserved_facts=list(state.pinned_facts),
            notes=f"Hierarchical compaction across {level} level(s)",
        )
