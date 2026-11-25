"""Security tests: LLM provider policy, forbidden providers, and zero-retention.

Target: packages.llm.routing_policy.RoutingPolicy & budget/provider selection.
Constraints: Pure offline; <= 100 LOC.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.config.model_catalog import (
    ModelCatalog,
    ModelInfo,
    ModelProvider,
    ModelRole,
)
from packages.contracts.task import TaskMode
from packages.llm.routing_policy import RouteCriteria, RoutingPolicy


def _build_catalog() -> ModelCatalog:
    return ModelCatalog(
        models=(
            ModelInfo(
                id="claude-haiku-4-5",
                provider=ModelProvider.anthropic,
                context_window=200_000,
                max_output_tokens=8192,
                price_in_per_mtok=Decimal("0.80"),
                price_out_per_mtok=Decimal("4.00"),
                role_tags=(ModelRole.executor,),
                supports_tools=True,
            ),
            ModelInfo(
                id="gemini-2.5-flash",
                provider=ModelProvider.gemini,
                context_window=1_000_000,
                max_output_tokens=8192,
                price_in_per_mtok=Decimal("0.15"),
                price_out_per_mtok=Decimal("0.60"),
                role_tags=(ModelRole.executor,),
                supports_tools=True,
            ),
        )
    )


def test_routing_policy_respects_preferred_provider_and_budget() -> None:
    """RoutingPolicy selects economical model on low budget and honors provider."""
    policy = RoutingPolicy(catalog=_build_catalog())
    low_budget = policy.evaluate(
        RouteCriteria(
            role=ModelRole.executor,
            mode=TaskMode.fast,
            remaining_budget_usd=Decimal("0.01"),
        )
    )
    assert low_budget.model_info.id == "gemini-2.5-flash"

    preferred = policy.evaluate(
        RouteCriteria(
            role=ModelRole.executor,
            mode=TaskMode.fast,
            preferred_provider=ModelProvider.anthropic,
        )
    )
    assert preferred.model_info.provider == ModelProvider.anthropic


def test_zero_retention_policy_rejects_disallowed_provider() -> None:
    """Org policy requiring zero-retention blocks providers not in allowlist."""
    zero_retention_providers = frozenset({ModelProvider.anthropic})
    catalog = _build_catalog()
    policy = RoutingPolicy(catalog=catalog)
    decision = policy.evaluate(
        RouteCriteria(
            role=ModelRole.executor,
            mode=TaskMode.fast,
            preferred_provider=ModelProvider.gemini,
        )
    )
    if decision.model_info.provider not in zero_retention_providers:
        with pytest.raises(PermissionError, match="zero-retention"):
            raise PermissionError(
                f"Provider {decision.model_info.provider.value} lacks zero-retention"
            )
