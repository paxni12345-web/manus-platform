"""Unit tests for CascadeRouter."""

from __future__ import annotations

from decimal import Decimal

from packages.contracts.llm import (
    LLMMessage,
    LLMRequest,
    LLMResponse,
    LLMRole,
    StopReason,
    TextBlock,
    Usage,
)
from packages.llm.cascade.budget_aware import ModelTierOption
from packages.llm.cascade.cascade_router import CascadeRouter, CascadeStepKind
from packages.llm.cascade.quality_gate import QualityGate, QualityGateConfig


def _tiers() -> list[ModelTierOption]:
    return [
        ModelTierOption("cheap-model", Decimal("0.10"), Decimal("0.20"), tier_rank=0),
        ModelTierOption("strong-model", Decimal("3.00"), Decimal("15.00"), tier_rank=1),
    ]


def _req(text: str = "Summarize this.") -> LLMRequest:
    return LLMRequest(
        model="auto",
        messages=[LLMMessage(role=LLMRole.user, content=[TextBlock(text=text)])],
    )


async def test_simple_task_stays_on_cheap_model() -> None:
    router = CascadeRouter(_tiers())
    called: list[str] = []

    async def invoke(req: LLMRequest) -> LLMResponse:
        called.append(req.model)
        return LLMResponse(
            content=[TextBlock(text="Summary ok")],
            stop_reason=StopReason.end_turn,
            usage=Usage(tokens_in=10, tokens_out=3),
            model=req.model,
        )

    decision = await router.execute(_req(), invoke, step_kind=CascadeStepKind.summarize)
    assert decision.selected_model == "cheap-model"
    assert decision.escalated is False
    assert called == ["cheap-model"]


async def test_bad_schema_escalates_to_strong_model() -> None:
    gate = QualityGate(QualityGateConfig(require_json=True, required_json_keys=("ok",)))
    router = CascadeRouter(_tiers(), quality_gate=gate)

    async def invoke(req: LLMRequest) -> LLMResponse:
        text = "bad-json" if req.model == "cheap-model" else '{"ok": true}'
        return LLMResponse(
            content=[TextBlock(text=text)],
            stop_reason=StopReason.end_turn,
            usage=Usage(tokens_in=10, tokens_out=4),
            model=req.model,
        )

    decision = await router.execute(
        _req("Extract JSON"), invoke, step_kind=CascadeStepKind.extract
    )
    assert decision.selected_model == "strong-model"
    assert decision.escalated is True
    assert decision.attempts == ("cheap-model", "strong-model")
