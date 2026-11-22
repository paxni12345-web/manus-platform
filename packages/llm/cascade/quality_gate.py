"""Quality gate evaluating whether a cheaper model response is acceptable.

Callers: packages/llm/cascade/cascade_router.py and unit tests.
Constraints: Fast deterministic checks (schema, required keys, tool_use, length)
plus optional judge callback; zero upper-layer deps.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass

from packages.contracts.llm import (
    LLMRequest,
    LLMResponse,
    StopReason,
    TextBlock,
    ToolUseBlock,
)


@dataclass(frozen=True, slots=True)
class QualityGateConfig:
    """Thresholds and structural constraints for response acceptance."""

    min_text_length: int = 1
    require_json: bool = False
    required_json_keys: tuple[str, ...] = ()
    allow_max_tokens_stop: bool = False


@dataclass(frozen=True, slots=True)
class QualityGateResult:
    """Outcome of quality gate verification."""

    passed: bool
    reason: str
    checks: tuple[str, ...]


class QualityGate:
    """Validates cheap-tier LLM responses before accepting or escalating."""

    def __init__(
        self,
        config: QualityGateConfig | None = None,
        *,
        judge_fn: Callable[[LLMRequest, LLMResponse], bool] | None = None,
    ) -> None:
        self._config = config or QualityGateConfig()
        self._judge_fn = judge_fn

    def evaluate(
        self,
        request: LLMRequest,
        response: LLMResponse,
        *,
        override_config: QualityGateConfig | None = None,
    ) -> QualityGateResult:
        """Return QualityGateResult indicating whether response passes."""
        cfg = override_config or self._config
        checks: list[str] = []

        if response.stop_reason == StopReason.error:
            return QualityGateResult(
                passed=False, reason="stop_reason_error", checks=("stop_reason",)
            )
        if (
            not cfg.allow_max_tokens_stop
            and response.stop_reason == StopReason.max_tokens
        ):
            return QualityGateResult(
                passed=False,
                reason="truncated_max_tokens",
                checks=("stop_reason",),
            )
        checks.append("stop_reason")

        has_tool_use = any(isinstance(b, ToolUseBlock) for b in response.content)
        text = "".join(
            b.text for b in response.content if isinstance(b, TextBlock)
        ).strip()

        if not has_tool_use and len(text) < cfg.min_text_length:
            return QualityGateResult(
                passed=False,
                reason="response_too_short",
                checks=(*checks, "min_length"),
            )
        checks.append("min_length")

        if cfg.require_json:
            try:
                parsed = json.loads(text)
            except ValueError:
                return QualityGateResult(
                    passed=False,
                    reason="invalid_json_schema",
                    checks=(*checks, "json_parse"),
                )
            if not isinstance(parsed, dict):
                return QualityGateResult(
                    passed=False,
                    reason="json_not_object",
                    checks=(*checks, "json_object"),
                )
            missing = [k for k in cfg.required_json_keys if k not in parsed]
            if missing:
                return QualityGateResult(
                    passed=False,
                    reason=f"missing_json_keys:{','.join(missing)}",
                    checks=(*checks, "json_keys"),
                )
            checks.append("json_schema")

        if self._judge_fn is not None and not self._judge_fn(request, response):
            return QualityGateResult(
                passed=False,
                reason="judge_rejected",
                checks=(*checks, "judge"),
            )
        if self._judge_fn is not None:
            checks.append("judge")

        return QualityGateResult(passed=True, reason="accepted", checks=tuple(checks))


__all__ = ["QualityGate", "QualityGateConfig", "QualityGateResult"]
