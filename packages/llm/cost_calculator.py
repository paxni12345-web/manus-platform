"""Exact Decimal USD cost calculation backed by model_catalog.yaml pricing.

Callers: packages/llm/usage_recorder.py, packages/llm/client.py, and unit tests.
Constraints: Strictly uses Decimal arithmetic (no floats); supports cache read/write.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Final

from packages.config.model_catalog import (
    ModelCatalog,
    ModelInfo,
    UnknownModelError,
    load_model_catalog,
)
from packages.contracts.llm import Usage

_ONE_MILLION: Final[Decimal] = Decimal("1000000")
_USD_QUANTUM: Final[Decimal] = Decimal("0.000001")
_ZERO_USD: Final[Decimal] = Decimal("0.000000")


@dataclass(frozen=True, slots=True)
class CostBreakdownResult:
    """Line-item Decimal USD cost breakdown for one LLM invocation."""

    model_id: str
    tokens_in: int
    tokens_out: int
    cache_read_tokens: int
    cache_write_tokens: int
    input_cost_usd: Decimal
    output_cost_usd: Decimal
    cache_read_cost_usd: Decimal
    cache_write_cost_usd: Decimal
    total_cost_usd: Decimal
    cache_savings_usd: Decimal


def _quantize(amount: Decimal) -> Decimal:
    return amount.quantize(_USD_QUANTUM, rounding=ROUND_HALF_UP)


def _component_cost(tokens: int, price_per_mtok: Decimal) -> Decimal:
    if tokens < 0:
        raise ValueError(f"Token count must be non-negative, got {tokens}")
    return _quantize((Decimal(tokens) * price_per_mtok) / _ONE_MILLION)


def compute_model_breakdown(model_info: ModelInfo, usage: Usage) -> CostBreakdownResult:
    """Compute exact itemized and total USD cost for model_info and usage."""
    in_cost = _component_cost(usage.tokens_in, model_info.price_in_per_mtok)
    out_cost = _component_cost(usage.tokens_out, model_info.price_out_per_mtok)
    cr_cost = _component_cost(
        usage.cache_read_tokens, model_info.price_cache_read_per_mtok
    )
    cw_cost = _component_cost(
        usage.cache_write_tokens, model_info.price_cache_write_per_mtok
    )
    total = model_info.calculate_cost_usd(
        tokens_in=usage.tokens_in,
        tokens_out=usage.tokens_out,
        cache_read_tokens=usage.cache_read_tokens,
        cache_write_tokens=usage.cache_write_tokens,
    )
    full_read_cost = _component_cost(
        usage.cache_read_tokens, model_info.price_in_per_mtok
    )
    savings = max(_ZERO_USD, _quantize(full_read_cost - cr_cost))
    return CostBreakdownResult(
        model_id=model_info.id,
        tokens_in=usage.tokens_in,
        tokens_out=usage.tokens_out,
        cache_read_tokens=usage.cache_read_tokens,
        cache_write_tokens=usage.cache_write_tokens,
        input_cost_usd=in_cost,
        output_cost_usd=out_cost,
        cache_read_cost_usd=cr_cost,
        cache_write_cost_usd=cw_cost,
        total_cost_usd=total,
        cache_savings_usd=savings,
    )


class CostCalculator:
    """Stateful helper computing exact Decimal USD costs from ModelCatalog."""

    def __init__(self, *, catalog: ModelCatalog | None = None) -> None:
        self._catalog = catalog or load_model_catalog()

    def calculate_cost(
        self,
        model_id: str,
        usage: Usage,
        *,
        allow_unknown: bool = False,
    ) -> Decimal:
        """Return total Decimal USD cost rounded to 6 decimal places."""
        try:
            info = self._catalog.get(model_id)
        except UnknownModelError:
            if allow_unknown:
                return _ZERO_USD
            raise
        return info.calculate_cost_usd(
            tokens_in=usage.tokens_in,
            tokens_out=usage.tokens_out,
            cache_read_tokens=usage.cache_read_tokens,
            cache_write_tokens=usage.cache_write_tokens,
        )

    def calculate_breakdown(
        self,
        model_id: str,
        usage: Usage,
        *,
        allow_unknown: bool = False,
    ) -> CostBreakdownResult:
        """Return component-by-component CostBreakdownResult for model_id and usage."""
        try:
            info = self._catalog.get(model_id)
        except UnknownModelError:
            if not allow_unknown:
                raise
            return CostBreakdownResult(
                model_id=model_id,
                tokens_in=usage.tokens_in,
                tokens_out=usage.tokens_out,
                cache_read_tokens=usage.cache_read_tokens,
                cache_write_tokens=usage.cache_write_tokens,
                input_cost_usd=_ZERO_USD,
                output_cost_usd=_ZERO_USD,
                cache_read_cost_usd=_ZERO_USD,
                cache_write_cost_usd=_ZERO_USD,
                total_cost_usd=_ZERO_USD,
                cache_savings_usd=_ZERO_USD,
            )
        return compute_model_breakdown(info, usage)

    def estimate_max_cost(
        self,
        model_id: str,
        input_tokens: int,
        max_output_tokens: int,
        *,
        allow_unknown: bool = False,
    ) -> Decimal:
        """Estimate worst-case USD spend before executing an LLM request."""
        return self.calculate_cost(
            model_id,
            Usage(tokens_in=max(0, input_tokens), tokens_out=max(0, max_output_tokens)),
            allow_unknown=allow_unknown,
        )


def calculate_usage_cost(
    model_id: str,
    usage: Usage,
    *,
    catalog: ModelCatalog | None = None,
    allow_unknown: bool = False,
) -> Decimal:
    """Convenience function computing Decimal USD spend for usage and model_id."""
    return CostCalculator(catalog=catalog).calculate_cost(
        model_id, usage, allow_unknown=allow_unknown
    )


__all__ = [
    "CostBreakdownResult",
    "CostCalculator",
    "calculate_usage_cost",
    "compute_model_breakdown",
]
