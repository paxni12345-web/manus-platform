"""Unit tests for QualityGate."""

from __future__ import annotations

from packages.contracts.llm import (
    LLMMessage,
    LLMRequest,
    LLMResponse,
    LLMRole,
    StopReason,
    TextBlock,
    Usage,
)
from packages.llm.cascade.quality_gate import QualityGate, QualityGateConfig


def _req() -> LLMRequest:
    return LLMRequest(
        model="cheap-model",
        messages=[LLMMessage(role=LLMRole.user, content=[TextBlock(text="extract")])],
    )


def _resp(text: str, stop: StopReason = StopReason.end_turn) -> LLMResponse:
    return LLMResponse(
        content=[TextBlock(text=text)],
        stop_reason=stop,
        usage=Usage(tokens_in=5, tokens_out=5),
        model="cheap-model",
    )


def test_quality_gate_rejects_invalid_json_schema() -> None:
    gate = QualityGate(
        QualityGateConfig(require_json=True, required_json_keys=("status", "items"))
    )
    bad = gate.evaluate(_req(), _resp("not valid json"))
    assert bad.passed is False
    assert bad.reason == "invalid_json_schema"

    missing = gate.evaluate(_req(), _resp('{"status": "ok"}'))
    assert missing.passed is False
    assert "missing_json_keys" in missing.reason

    good = gate.evaluate(_req(), _resp('{"status": "ok", "items": []}'))
    assert good.passed is True


def test_quality_gate_rejects_max_tokens_and_judge_failure() -> None:
    gate = QualityGate(judge_fn=lambda _r, resp: "approved" in str(resp.content[0]))
    trunc = gate.evaluate(_req(), _resp("approved", stop=StopReason.max_tokens))
    assert trunc.passed is False
    assert trunc.reason == "truncated_max_tokens"

    rejected = gate.evaluate(_req(), _resp("nope"))
    assert rejected.passed is False
    assert rejected.reason == "judge_rejected"
