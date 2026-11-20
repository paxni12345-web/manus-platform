"""Unit tests for packages/llm/router.py."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.config.model_catalog import ModelProvider, ModelRole
from packages.config.settings import LLMSettings
from packages.contracts.llm import (
    ImageBlock,
    LLMMessage,
    LLMRequest,
    LLMRole,
    TextBlock,
)
from packages.contracts.task import TaskMode
from packages.contracts.tool import ToolSpec
from packages.llm.router import ModelRouter, get_router


@pytest.mark.unit
def test_router_assigns_distinct_models_by_role_and_mode() -> None:
    """Planner/judge/executor/summarizer select role-appropriate models across modes."""
    router = get_router()

    deep_planner = router.model_for_role(ModelRole.planner, mode=TaskMode.deep)
    fast_planner = router.model_for_role(ModelRole.planner, mode=TaskMode.fast)
    executor = router.model_for_role(ModelRole.executor, mode=TaskMode.deep)
    summarizer = router.model_for_role(ModelRole.summarizer, mode=TaskMode.deep)
    judge = router.model_for_role(ModelRole.judge, mode=TaskMode.deep)

    assert deep_planner == "claude-opus-4-6"
    assert fast_planner == "claude-sonnet-4-6"
    assert executor == "claude-sonnet-4-6"
    assert summarizer == "claude-haiku-4-5"
    assert judge == "claude-opus-4-6"
    assert len({deep_planner, executor, summarizer}) == 3


@pytest.mark.unit
def test_router_downgrades_on_low_remaining_budget() -> None:
    """Tight remaining budget steps down from Opus to a lower-cost model."""
    router = ModelRouter()
    normal = router.select(1_000, role=ModelRole.planner, mode=TaskMode.deep)
    tight = router.select(
        1_000,
        role=ModelRole.planner,
        mode=TaskMode.deep,
        remaining_budget_usd=Decimal("0.01"),
    )

    assert normal.model_id == "claude-opus-4-6"
    assert tight.model_id != "claude-opus-4-6"
    assert "low_budget" in tight.reason
    assert tight.model_info.price_out_per_mtok < normal.model_info.price_out_per_mtok


@pytest.mark.unit
def test_router_detects_vision_and_tools_from_request() -> None:
    """ImageBlock and ToolSpec flags filter out incompatible models automatically."""
    router = ModelRouter()
    req = LLMRequest(
        model="claude-sonnet-4-6",
        messages=[
            LLMMessage(
                role=LLMRole.user,
                content=[
                    TextBlock(text="Inspect chart"),
                    ImageBlock(media_type="image/png", data_or_ref="base64data"),
                ],
            )
        ],
        tools=[
            ToolSpec(
                name="calc",
                description="Calculator",
                json_schema={"type": "object", "properties": {}},
            )
        ],
    )

    selection = router.select(
        req,
        role=ModelRole.summarizer,
        preferred_provider="openai_compat",
    )

    assert selection.provider == ModelProvider.openai_compat.value
    assert selection.model_info.supports_vision is True
    assert selection.model_info.supports_tools is True
    assert selection.estimated_tokens > 0
    assert all(m.supports_vision for m in selection.fallback_models)


@pytest.mark.unit
def test_router_honors_explicit_model_and_llm_settings() -> None:
    """Settings primary_provider and explicit_model direct provider choice."""
    settings = LLMSettings(_env_file=None, primary_provider="gemini")  # type: ignore[call-arg]
    router = get_router(settings=settings)

    from_settings = router.select(role=ModelRole.summarizer)
    assert from_settings.provider == ModelProvider.gemini.value
    assert from_settings.model_id == "gemini-2.5-flash"

    explicit = router.select(role=ModelRole.executor, explicit_model="gpt-4o-mini")
    assert explicit.model_id == "gpt-4o-mini"
    assert explicit.provider == ModelProvider.openai_compat.value
