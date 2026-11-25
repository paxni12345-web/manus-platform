"""Price book converting LLM tokens, sandbox seconds, and tools into Decimal credits.

Callers: MeteringService, ReserveService, and cost estimation.
Constraints: Strict Decimal arithmetic; never use float for money or credits.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Final

from packages.contracts.errors import AppError, ErrorCode

CREDITS_PER_USD: Final[Decimal] = Decimal("100")
DEFAULT_MARKUP: Final[Decimal] = Decimal("1.20")
CREDIT_QUANTUM: Final[Decimal] = Decimal("0.000001")
_MTOK = Decimal("1000000")


@dataclass(frozen=True, slots=True)
class ModelPrice:
    """USD per 1M tokens for a single model."""

    input_per_mtok: Decimal
    output_per_mtok: Decimal
    cache_read_per_mtok: Decimal = Decimal("0")
    cache_write_per_mtok: Decimal = Decimal("0")


MODEL_PRICES_PER_MTOK: Final[dict[str, ModelPrice]] = {
    "claude-opus-4-6": ModelPrice(
        Decimal("15.00"), Decimal("75.00"), Decimal("1.50"), Decimal("18.75")
    ),
    "claude-sonnet-4-6": ModelPrice(
        Decimal("3.00"), Decimal("15.00"), Decimal("0.30"), Decimal("3.75")
    ),
    "claude-haiku-4-5": ModelPrice(
        Decimal("0.80"), Decimal("4.00"), Decimal("0.08"), Decimal("1.00")
    ),
    "gemini-2.5-pro": ModelPrice(Decimal("1.25"), Decimal("10.00"), Decimal("0.31")),
    "gemini-2.5-flash": ModelPrice(Decimal("0.15"), Decimal("0.60"), Decimal("0.0375")),
    "gpt-4o": ModelPrice(Decimal("2.50"), Decimal("10.00"), Decimal("1.25")),
    "gpt-4o-mini": ModelPrice(Decimal("0.15"), Decimal("0.60"), Decimal("0.075")),
}

SANDBOX_USD_PER_SEC: Final[Decimal] = Decimal("0.000200")

TOOL_USD_PRICES: Final[dict[str, Decimal]] = {
    "web_search": Decimal("0.001000"),
    "image_gen": Decimal("0.040000"),
    "video_gen": Decimal("0.250000"),
    "tts": Decimal("0.005000"),
    "stt": Decimal("0.003000"),
}


def usd_to_credits(
    usd: Decimal,
    *,
    markup: Decimal = DEFAULT_MARKUP,
    credits_per_usd: Decimal = CREDITS_PER_USD,
) -> Decimal:
    """Convert raw USD cost to billed credits with markup, quantized to 6dp."""
    if usd < Decimal("0") or markup < Decimal("0"):
        raise AppError(ErrorCode.VALIDATION_ERROR, "USD and markup must be >= 0")
    raw = usd * markup * credits_per_usd
    return raw.quantize(CREDIT_QUANTUM, rounding=ROUND_HALF_UP)


class PriceBook:
    """Configurable price book for LLM, sandbox, and specialized tool usage."""

    def __init__(
        self,
        *,
        model_prices: dict[str, ModelPrice] | None = None,
        sandbox_usd_per_sec: Decimal = SANDBOX_USD_PER_SEC,
        tool_usd_prices: dict[str, Decimal] | None = None,
        markup: Decimal = DEFAULT_MARKUP,
        credits_per_usd: Decimal = CREDITS_PER_USD,
    ) -> None:
        self.model_prices = dict(model_prices or MODEL_PRICES_PER_MTOK)
        self.sandbox_usd_per_sec = sandbox_usd_per_sec
        self.tool_usd_prices = dict(tool_usd_prices or TOOL_USD_PRICES)
        self.markup = markup
        self.credits_per_usd = credits_per_usd

    def llm_credits(
        self,
        model: str,
        *,
        tokens_in: int = 0,
        tokens_out: int = 0,
        cache_read_tokens: int = 0,
        cache_write_tokens: int = 0,
    ) -> Decimal:
        """Compute billed credits for an LLM invocation."""
        if min(tokens_in, tokens_out, cache_read_tokens, cache_write_tokens) < 0:
            raise AppError(
                ErrorCode.VALIDATION_ERROR, "Token counts must be non-negative"
            )
        price = self.model_prices.get(model)
        if price is None:
            raise AppError(ErrorCode.VALIDATION_ERROR, f"Unknown model: {model!r}")
        usd = (
            Decimal(tokens_in) * price.input_per_mtok / _MTOK
            + Decimal(tokens_out) * price.output_per_mtok / _MTOK
            + Decimal(cache_read_tokens) * price.cache_read_per_mtok / _MTOK
            + Decimal(cache_write_tokens) * price.cache_write_per_mtok / _MTOK
        )
        return usd_to_credits(
            usd, markup=self.markup, credits_per_usd=self.credits_per_usd
        )

    def sandbox_credits(self, seconds: Decimal) -> Decimal:
        """Compute billed credits for sandbox execution duration."""
        if seconds < Decimal("0"):
            raise AppError(
                ErrorCode.VALIDATION_ERROR, "Sandbox seconds must be non-negative"
            )
        usd = seconds * self.sandbox_usd_per_sec
        return usd_to_credits(
            usd, markup=self.markup, credits_per_usd=self.credits_per_usd
        )

    def tool_credits(self, tool_name: str, *, units: int = 1) -> Decimal:
        """Compute billed credits for specialized tool calls."""
        if units < 0:
            raise AppError(ErrorCode.VALIDATION_ERROR, "Tool units must be >= 0")
        unit_usd = self.tool_usd_prices.get(tool_name, Decimal("0"))
        usd = unit_usd * Decimal(units)
        return usd_to_credits(
            usd, markup=self.markup, credits_per_usd=self.credits_per_usd
        )


__all__ = [
    "CREDITS_PER_USD",
    "DEFAULT_MARKUP",
    "MODEL_PRICES_PER_MTOK",
    "SANDBOX_USD_PER_SEC",
    "TOOL_USD_PRICES",
    "ModelPrice",
    "PriceBook",
    "usd_to_credits",
]
