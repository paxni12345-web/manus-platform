"""Image downscale strategy: reduces old images while preserving recent ones."""

from __future__ import annotations

from packages.context.ext2.strategies.base import (
    CompactionPlan,
    ContextItem,
    ContextState,
    StrategyAction,
    estimate_tokens,
)


class ImageDownscaleStrategy:
    """Downscales or caption-replaces older images; keeps latest image(s) intact."""

    name: str = "image_downscale"

    def __init__(
        self,
        *,
        keep_recent_images: int = 1,
        downscaled_tokens: int = 64,
    ) -> None:
        self._keep_recent_images = max(1, keep_recent_images)
        self._downscaled_tokens = max(16, downscaled_tokens)

    def plan(self, state: ContextState, budget: int) -> CompactionPlan:
        """Replace or downscale oldest image items until within budget."""
        before = state.total_tokens()
        items = list(state.items)
        image_indices = [idx for idx, item in enumerate(items) if item.kind == "image"]

        if before <= budget or len(image_indices) <= self._keep_recent_images:
            return CompactionPlan(
                strategy_name=self.name,
                actions=[],
                resulting_items=items,
                estimated_tokens_before=before,
                estimated_tokens_after=before,
                preserved_facts=list(state.pinned_facts),
                notes="No older images to downscale",
            )

        protected_indices = set(image_indices[-self._keep_recent_images :])
        actions: list[StrategyAction] = []
        current_tokens = before

        for idx in image_indices:
            if current_tokens <= budget:
                break
            if idx in protected_indices:
                continue
            item = items[idx]
            if item.pinned:
                continue

            old_tokens = item.effective_tokens()
            caption = str(item.metadata.get("caption", item.content[:80]))
            if (
                old_tokens > self._downscaled_tokens
                and current_tokens - (old_tokens - self._downscaled_tokens) > budget
            ):
                # Replace with text caption if downscaling alone is insufficient
                new_text = f"[image-caption s{item.step}] {caption}"
                new_tokens = estimate_tokens(new_text)
                new_kind = "image_caption"
                action_type = "drop"
            else:
                new_text = f"[image-downscaled s{item.step}] {caption}"
                new_tokens = min(old_tokens, self._downscaled_tokens)
                new_kind = "image_downscaled"
                action_type = "downscale"

            saved = max(0, old_tokens - new_tokens)
            items[idx] = ContextItem(
                item_id=item.item_id,
                role=item.role,
                content=new_text,
                tokens=new_tokens,
                step=item.step,
                kind=new_kind,
                pinned=item.pinned,
                metadata={**item.metadata, "downscaled": True},
            )
            current_tokens -= saved
            actions.append(
                StrategyAction(
                    action_type=action_type,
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
            notes=f"Downscaled/captioned {len(actions)} image(s)",
        )
