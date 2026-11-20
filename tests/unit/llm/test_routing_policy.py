"""Unit tests for packages/llm/routing_policy.py."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.config.model_catalog import (
    ModelCatalog,
    ModelInfo,
    ModelProvider,
    ModelRole,
    load_model_catalog,
)
from packages.config.settings import LLMSettings
from packages.contracts.task import TaskMode
from packages.llm.routing_policy import (
    MODE_ROLE_DEFAULTS,
    RouteCriteria,
    RoutingPolicy,
)


@pytest.mark.unit
@pytest.mark.parametrize("mode", [TaskMode.fast, TaskMode.deep])
@pytest.mark.parametrize(
    "role",
    [ModelRole.planner, ModelRole.executor, ModelRole.summarizer, ModelRole.judge],
)
def test_routing_policy_covers_all_roles_and_modes(
    mode: TaskMode, role: ModelRole
) -> None:
    """Every (mode, role) combination resolves to its configured catalog default."""
    policy = RoutingPolicy()
    decision = policy.evaluate(RouteCriteria(role=role, mode=mode))

    assert decision.model_info.id == MODE_ROLE_DEFAULTS[mode][role]
    assert decision.role == role
    assert decision.mode == mode
    assert f"mode:{mode.value}:{role.value}" in decision.reason
    assert len(decision.fallback_chain) == len(policy.catalog) - 1


@pytest.mark.unit
def test_routing_policy_escalates_on_long_context() -> None:
    """Context exceeding 85% headroom escalates to a 1M-window model."""
    policy = RoutingPolicy(context_headroom_ratio=0.85)
    decision = policy.evaluate(
        RouteCriteria(
            role=ModelRole.executor,
            mode=TaskMode.fast,
            estimated_tokens=180_000,
        )
    )

    assert decision.model_info.context_window >= 180_000
    assert decision.model_info.provider == ModelProvider.gemini
    assert "long_context" in decision.reason


@pytest.mark.unit
def test_routing_policy_downgrades_on_low_budget() -> None:
    """Low remaining budget switches an expensive planner to a cheaper model."""
    policy = RoutingPolicy(low_budget_threshold_usd=Decimal("0.05"))
    decision = policy.evaluate(
        RouteCriteria(
            role=ModelRole.planner,
            mode=TaskMode.deep,
            remaining_budget_usd=Decimal("0.02"),
        )
    )

    opus = policy.catalog.get("claude-opus-4-6")
    chosen = decision.model_info
    assert (chosen.price_in_per_mtok + chosen.price_out_per_mtok) < (
        opus.price_in_per_mtok + opus.price_out_per_mtok
    )
    assert "low_budget" in decision.reason


@pytest.mark.unit
def test_routing_policy_filters_vision_and_orders_cross_provider_fallbacks() -> None:
    """Vision requests exclude text-only models and rank other providers first."""
    policy = RoutingPolicy()
    decision = policy.evaluate(
        RouteCriteria(
            role=ModelRole.summarizer,
            mode=TaskMode.fast,
            require_vision=True,
            require_tools=True,
        )
    )

    assert decision.model_info.supports_vision is True
    assert all(m.supports_vision for m in decision.fallback_chain)
    assert all(m.id != "llama-3.3-70b-versatile" for m in decision.fallback_chain)
    first_fallback = decision.fallback_chain[0]
    assert first_fallback.provider != decision.model_info.provider


@pytest.mark.unit
def test_routing_policy_respects_settings_and_explicit_model() -> None:
    """Explicit model and custom LLMSettings defaults override mode defaults."""
    settings = LLMSettings(_env_file=None, default_planner_model="gpt-4o")  # type: ignore[call-arg]
    policy = RoutingPolicy(settings=settings)

    from_settings = policy.evaluate(
        RouteCriteria(role=ModelRole.planner, mode=TaskMode.fast)
    )
    assert from_settings.model_info.id == "gpt-4o"
    assert from_settings.reason == "settings:planner"

    from_explicit = policy.evaluate(
        RouteCriteria(
            role=ModelRole.planner,
            mode=TaskMode.fast,
            explicit_model="gemini-2.5-pro",
        )
    )
    assert from_explicit.model_info.id == "gemini-2.5-pro"
    assert from_explicit.reason == "explicit_model"


@pytest.mark.unit
def test_routing_policy_rejects_invalid_headroom_and_handles_custom_catalog() -> None:
    """Invalid headroom raises ValueError; custom catalogs support fallback lookup."""
    with pytest.raises(ValueError, match="context_headroom_ratio"):
        RoutingPolicy(context_headroom_ratio=0.05)

    base = load_model_catalog().list_models()[0]
    custom = ModelCatalog(
        [
            ModelInfo(
                id="mini-custom",
                provider=ModelProvider.openai_compat,
                context_window=32_000,
                price_in_per_mtok=Decimal("0.10"),
                price_out_per_mtok=Decimal("0.20"),
                role_tags=(ModelRole.executor,),
            ),
            base.model_copy(update={"id": "large-custom"}),
        ]
    )
    decision = RoutingPolicy(catalog=custom).evaluate(
        RouteCriteria(role=ModelRole.summarizer, mode=TaskMode.fast)
    )
    assert decision.model_info.id == "mini-custom"
