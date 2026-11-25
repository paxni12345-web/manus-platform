"""Integration test: CascadeRouter cost savings and quality-gate escalation.

Target: CascadeRouter, ModelTierOption, QualityGateConfig.
Constraints: Pure offline with deterministic async invoke_fn; <= 130 LOC.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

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
from packages.llm.cascade.quality_gate import QualityGateConfig


def _make_request(prompt: str) -> LLMRequest:
    return LLMRequest(
        model="cheap-tier",
        messages=[LLMMessage(role=LLMRole.user, content=[TextBlock(text=prompt)])],
        max_tokens=256,
    )


def _make_response(model: str, text: str) -> LLMResponse:
    return LLMResponse(
        model=model,
        content=[TextBlock(text=text)],
        stop_reason=StopReason.end_turn,
        usage=Usage(tokens_in=100, tokens_out=50),
    )


@pytest.mark.asyncio
async def test_cascade_saves_cost_on_easy_and_escalates_on_bad_schema() -> None:
    """Easy tasks stay on cheap tier; invalid JSON schema escalates to strong tier."""
    tiers = [
        ModelTierOption(
            model_id="cheap-tier",
            price_in_per_mtok=Decimal("0.10"),
            price_out_per_mtok=Decimal("0.40"),
            tier_rank=0,
        ),
        ModelTierOption(
            model_id="strong-tier",
            price_in_per_mtok=Decimal("3.00"),
            price_out_per_mtok=Decimal("15.00"),
            tier_rank=1,
        ),
    ]
    router = CascadeRouter(tiers)

    async def invoke_easy(req: LLMRequest) -> LLMResponse:
        return _make_response(req.model, '{"status": "ok"}')

    easy_decision = await router.execute(
        _make_request("Summarize this short note"),
        invoke_easy,
        step_kind=CascadeStepKind.summarize,
        gate_config=QualityGateConfig(
            require_json=True, required_json_keys=("status",)
        ),
    )
    assert easy_decision.selected_model == "cheap-tier"
    assert easy_decision.escalated is False
    assert easy_decision.attempts == ("cheap-tier",)

    async def invoke_escalate(req: LLMRequest) -> LLMResponse:
        if req.model == "cheap-tier":
            return _make_response(req.model, "not-valid-json")
        return _make_response(req.model, '{"status": "ok", "count": 3}')

    esc_decision = await router.execute(
        _make_request("Extract structured JSON fields"),
        invoke_escalate,
        step_kind=CascadeStepKind.extract,
        gate_config=QualityGateConfig(
            require_json=True, required_json_keys=("status", "count")
        ),
    )
    assert esc_decision.selected_model == "strong-tier"
    assert esc_decision.escalated is True
    assert esc_decision.attempts == ("cheap-tier", "strong-tier")
