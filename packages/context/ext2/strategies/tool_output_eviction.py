"""Tool output eviction strategy: offload large tool outputs to external pointers."""

from __future__ import annotations

from pathlib import Path

from packages.context.ext2.strategies.base import (
    CompactionPlan,
    ContextItem,
    ContextState,
    StrategyAction,
    estimate_tokens,
)


class EvictionStore:
    """Stores evicted tool output payloads in memory and optionally on disk."""

    def __init__(self, root_dir: Path | None = None) -> None:
        self._root_dir = root_dir
        self._memory: dict[str, str] = {}
        if self._root_dir is not None:
            self._root_dir.mkdir(parents=True, exist_ok=True)

    def put(self, item_id: str, content: str) -> str:
        """Persist content and return a deterministic pointer string."""
        safe_id = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in item_id)
        self._memory[safe_id] = content
        if self._root_dir is not None:
            file_path = self._root_dir / f"{safe_id}.txt"
            file_path.write_text(content, encoding="utf-8")
            return f"evicted://{safe_id}@{file_path}"
        return f"evicted://{safe_id}"

    def get(self, pointer: str) -> str:
        """Retrieve evicted content using its pointer string."""
        if not pointer.startswith("evicted://"):
            raise ValueError(f"Invalid eviction pointer: {pointer!r}")
        body = pointer.removeprefix("evicted://")
        safe_id, _, path_part = body.partition("@")
        if safe_id in self._memory:
            return self._memory[safe_id]
        if path_part:
            file_path = Path(path_part)
            if file_path.exists():
                text = file_path.read_text(encoding="utf-8")
                self._memory[safe_id] = text
                return text
        raise KeyError(f"Evicted content not found for pointer: {pointer!r}")


class ToolOutputEvictionStrategy:
    """Offloads large tool outputs to EvictionStore, leaving pointer + short preview."""

    name: str = "tool_output_eviction"

    def __init__(
        self,
        store: EvictionStore | None = None,
        *,
        min_evict_tokens: int = 80,
        preview_chars: int = 120,
        keep_recent: int = 1,
    ) -> None:
        self.store = store if store is not None else EvictionStore()
        self._min_evict_tokens = max(1, min_evict_tokens)
        self._preview_chars = max(20, preview_chars)
        self._keep_recent = max(0, keep_recent)

    def plan(self, state: ContextState, budget: int) -> CompactionPlan:
        """Evict largest/oldest eligible tool outputs until within budget."""
        before = state.total_tokens()
        if before <= budget:
            return CompactionPlan(
                strategy_name=self.name,
                actions=[],
                resulting_items=list(state.items),
                estimated_tokens_before=before,
                estimated_tokens_after=before,
                preserved_facts=list(state.pinned_facts),
                notes="Already within budget",
            )

        items = list(state.items)
        protected_tail = (
            len(items) - self._keep_recent if self._keep_recent > 0 else len(items)
        )
        actions: list[StrategyAction] = []
        current_tokens = before

        for idx, item in enumerate(items):
            if current_tokens <= budget:
                break
            if idx >= protected_tail:
                continue
            if item.pinned or item.kind != "tool_output":
                continue
            item_tokens = item.effective_tokens()
            if item_tokens < self._min_evict_tokens:
                continue

            pointer = self.store.put(item.item_id, item.content)
            preview = item.content.strip().replace("\n", " ")[: self._preview_chars]
            replacement = f"[evicted ptr={pointer}] {preview}..."
            rep_tokens = estimate_tokens(replacement)
            saved = max(0, item_tokens - rep_tokens)

            items[idx] = ContextItem(
                item_id=item.item_id,
                role=item.role,
                content=replacement,
                tokens=rep_tokens,
                step=item.step,
                kind="tool_evicted",
                pinned=item.pinned,
                metadata={**item.metadata, "evicted_pointer": pointer},
            )
            current_tokens -= saved
            actions.append(
                StrategyAction(
                    action_type="evict",
                    target_ids=[item.item_id],
                    replacement_text=replacement,
                    saved_tokens=saved,
                    pointer=pointer,
                )
            )

        after = max(0, current_tokens)
        return CompactionPlan(
            strategy_name=self.name,
            actions=actions,
            resulting_items=items,
            estimated_tokens_before=before,
            estimated_tokens_after=after,
            preserved_facts=list(state.pinned_facts),
            notes=f"Evicted {len(actions)} tool output(s)",
        )
