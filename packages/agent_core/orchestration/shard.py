"""Token and budget-aware sharding for wide research and batch tasks.

Callers: agent_core/orchestration/map_reduce.py.
Constraints: Every shard stays within max_tokens and max_cost_usd bounds.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class ResearchShard[T]:
    """Single bounded batch of items assigned to a subagent."""

    index: int
    items: tuple[T, ...]
    estimated_tokens: int
    estimated_cost_usd: Decimal


def _default_tokens(item: object) -> int:
    return max(1, len(str(item)) // 4 + 16)


def shard_items[T](
    items: Sequence[T],
    *,
    max_tokens_per_shard: int = 2000,
    max_cost_per_shard: Decimal = Decimal("0.10"),
    cost_per_1k_tokens: Decimal = Decimal("0.01"),
    token_estimator: Callable[[T], int] | None = None,
) -> list[ResearchShard[T]]:
    """Partition items into shards respecting token and USD budget caps."""
    if max_tokens_per_shard <= 0:
        raise ValueError("max_tokens_per_shard must be positive")
    if max_cost_per_shard <= Decimal(0):
        raise ValueError("max_cost_per_shard must be positive")
    if not items:
        return []

    est_fn = token_estimator or _default_tokens
    shards: list[ResearchShard[T]] = []
    cur_items: list[T] = []
    cur_tokens = 0
    cur_cost = Decimal(0)

    for item in items:
        item_tokens = max(1, est_fn(item))
        item_cost = (Decimal(item_tokens) / Decimal(1000)) * cost_per_1k_tokens
        if item_tokens > max_tokens_per_shard or item_cost > max_cost_per_shard:
            raise ValueError(
                f"Single item ({item_tokens} tok, ${item_cost}) exceeds shard limit"
            )

        would_exceed_tokens = cur_tokens + item_tokens > max_tokens_per_shard
        would_exceed_cost = cur_cost + item_cost > max_cost_per_shard
        if cur_items and (would_exceed_tokens or would_exceed_cost):
            shards.append(
                ResearchShard(
                    index=len(shards),
                    items=tuple(cur_items),
                    estimated_tokens=cur_tokens,
                    estimated_cost_usd=cur_cost,
                )
            )
            cur_items = []
            cur_tokens = 0
            cur_cost = Decimal(0)

        cur_items.append(item)
        cur_tokens += item_tokens
        cur_cost += item_cost

    if cur_items:
        shards.append(
            ResearchShard(
                index=len(shards),
                items=tuple(cur_items),
                estimated_tokens=cur_tokens,
                estimated_cost_usd=cur_cost,
            )
        )
    return shards
