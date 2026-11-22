"""Unit tests for packages/agent_core/orchestration/shard.py."""

from __future__ import annotations

from decimal import Decimal

from packages.agent_core.orchestration.shard import shard_items


def test_shards_stay_within_token_and_budget_limits() -> None:
    items = [f"company-{i}" for i in range(25)]
    shards = shard_items(
        items,
        max_tokens_per_shard=100,
        max_cost_per_shard=Decimal("0.002"),
        token_estimator=lambda _x: 20,
    )
    assert len(shards) >= 5
    for shard in shards:
        assert shard.estimated_tokens <= 100
        assert shard.estimated_cost_usd <= Decimal("0.002")
    assert sum(len(s.items) for s in shards) == 25
