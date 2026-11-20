"""YAML-backed LLM model catalog, role lookup, and exact Decimal pricing.

Callers: LLM router, routing_policy, cost_calculator, and config settings.
Constraints: Uses Decimal pricing (no float); raises UnknownModelError on missing ID.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, Final, TypeAlias

import yaml
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, field_validator

from packages.contracts.errors import AppError, ErrorCode

DEFAULT_CATALOG_PATH: Final[Path] = Path(__file__).with_name("model_catalog.yaml")
_ONE_MILLION: Final[Decimal] = Decimal("1000000")
_USD_QUANTUM: Final[Decimal] = Decimal("0.000001")


class ModelProvider(StrEnum):
    """Supported LLM provider identifiers in model_catalog.yaml."""

    anthropic = "anthropic"
    gemini = "gemini"
    openai_compat = "openai-compat"


class ModelRole(StrEnum):
    """Logical agent execution roles used for model routing."""

    planner = "planner"
    executor = "executor"
    summarizer = "summarizer"
    judge = "judge"


def _reject_float_price(value: Any) -> Any:
    if isinstance(value, bool | float):
        raise ValueError("Model price must be Decimal, int, or decimal string")
    return value


def _normalize_provider(value: Any) -> Any:
    if isinstance(value, str) and value == "openai_compat":
        return ModelProvider.openai_compat.value
    return value


PriceUsd: TypeAlias = Annotated[
    Decimal,
    BeforeValidator(_reject_float_price),
    Field(ge=Decimal(0), max_digits=12, decimal_places=6),
]


class UnknownModelError(AppError, LookupError):
    """Raised when looking up a model ID that does not exist in the catalog."""

    def __init__(self, model_id: str) -> None:
        super().__init__(
            ErrorCode.VALIDATION_ERROR,
            f"Unknown model id: {model_id!r}",
            details={"model_id": model_id},
        )


class ModelInfo(BaseModel):
    """Metadata, pricing per 1M tokens, capabilities, and routing roles."""

    model_config = ConfigDict(frozen=True)

    id: str = Field(min_length=1)
    provider: Annotated[ModelProvider, BeforeValidator(_normalize_provider)]
    context_window: int = Field(gt=0)
    max_output_tokens: int = Field(default=8192, gt=0)
    price_in_per_mtok: PriceUsd
    price_out_per_mtok: PriceUsd
    price_cache_read_per_mtok: PriceUsd = Decimal("0")
    price_cache_write_per_mtok: PriceUsd = Decimal("0")
    supports_tools: bool = True
    supports_vision: bool = True
    role_tags: tuple[ModelRole, ...] = Field(min_length=1)

    @property
    def price_in(self) -> Decimal:
        """Input token price per 1M tokens (USD)."""
        return self.price_in_per_mtok

    @property
    def price_out(self) -> Decimal:
        """Output token price per 1M tokens (USD)."""
        return self.price_out_per_mtok

    @property
    def price_cache_read(self) -> Decimal:
        """Cache-read token price per 1M tokens (USD)."""
        return self.price_cache_read_per_mtok

    @property
    def price_cache_write(self) -> Decimal:
        """Cache-write token price per 1M tokens (USD)."""
        return self.price_cache_write_per_mtok

    def calculate_cost_usd(
        self,
        *,
        tokens_in: int = 0,
        tokens_out: int = 0,
        cache_read_tokens: int = 0,
        cache_write_tokens: int = 0,
    ) -> Decimal:
        """Calculate exact USD cost from token counts rounded to 6 decimal places."""
        for count in (tokens_in, tokens_out, cache_read_tokens, cache_write_tokens):
            if count < 0:
                raise ValueError(f"Token count must be non-negative, got {count}")
        total = (
            Decimal(tokens_in) * self.price_in_per_mtok
            + Decimal(tokens_out) * self.price_out_per_mtok
            + Decimal(cache_read_tokens) * self.price_cache_read_per_mtok
            + Decimal(cache_write_tokens) * self.price_cache_write_per_mtok
        ) / _ONE_MILLION
        return total.quantize(_USD_QUANTUM, rounding=ROUND_HALF_UP)


def _index_by_id(models: Sequence[ModelInfo]) -> dict[str, ModelInfo]:
    by_id: dict[str, ModelInfo] = {}
    for model in models:
        if model.id in by_id:
            raise ValueError(f"Duplicate model id in catalog: {model.id!r}")
        by_id[model.id] = model
    return by_id


class _CatalogDocument(BaseModel):
    version: int = Field(ge=1)
    models: list[ModelInfo] = Field(min_length=1)

    @field_validator("models")
    @classmethod
    def _ensure_unique_ids(cls, value: list[ModelInfo]) -> list[ModelInfo]:
        _index_by_id(value)
        return value


class ModelCatalog:
    """In-memory indexed catalog supporting lookup by id, provider, and role."""

    def __init__(self, models: Sequence[ModelInfo]) -> None:
        self._by_id: dict[str, ModelInfo] = _index_by_id(models)
        self._models: tuple[ModelInfo, ...] = tuple(self._by_id.values())

    def __len__(self) -> int:
        return len(self._models)

    def __contains__(self, model_id: object) -> bool:
        return isinstance(model_id, str) and model_id in self._by_id

    def get(self, model_id: str) -> ModelInfo:
        """Return ModelInfo for model_id or raise UnknownModelError."""
        model = self._by_id.get(model_id)
        if model is None:
            raise UnknownModelError(model_id)
        return model

    def list_models(self) -> tuple[ModelInfo, ...]:
        """Return all cataloged models in declaration order."""
        return self._models

    def find_by_provider(self, provider: ModelProvider | str) -> list[ModelInfo]:
        """Return all models belonging to the requested provider."""
        target = ModelProvider(_normalize_provider(str(provider)))
        return [m for m in self._models if m.provider == target]

    def find_by_role(
        self, role: ModelRole | str, *, provider: ModelProvider | str | None = None
    ) -> list[ModelInfo]:
        """Return models tagged with role, optionally filtered by provider."""
        target_role = ModelRole(str(role))
        target_provider = (
            ModelProvider(_normalize_provider(str(provider)))
            if provider is not None
            else None
        )
        return [
            m
            for m in self._models
            if target_role in m.role_tags
            and (target_provider is None or m.provider == target_provider)
        ]

    def default_for_role(
        self, role: ModelRole | str, *, provider: ModelProvider | str | None = None
    ) -> ModelInfo:
        """Return the first matching model for role (and optional provider)."""
        matches = self.find_by_role(role, provider=provider)
        if not matches:
            raise UnknownModelError(f"role={role}, provider={provider}")
        return matches[0]

    def calculate_cost_usd(
        self,
        model_id: str,
        *,
        tokens_in: int = 0,
        tokens_out: int = 0,
        cache_read_tokens: int = 0,
        cache_write_tokens: int = 0,
    ) -> Decimal:
        """Compute USD cost for model_id and token counts using Decimal."""
        return self.get(model_id).calculate_cost_usd(
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cache_read_tokens=cache_read_tokens,
            cache_write_tokens=cache_write_tokens,
        )


@lru_cache(maxsize=1)
def _load_default_catalog() -> ModelCatalog:
    return load_model_catalog(DEFAULT_CATALOG_PATH)


def load_model_catalog(path: Path | None = None) -> ModelCatalog:
    """Load the model catalog from path, or return the cached default catalog."""
    if path is None:
        return _load_default_catalog()
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    return ModelCatalog(_CatalogDocument.model_validate(raw).models)


__all__ = [
    "DEFAULT_CATALOG_PATH",
    "ModelCatalog",
    "ModelInfo",
    "ModelProvider",
    "ModelRole",
    "PriceUsd",
    "UnknownModelError",
    "load_model_catalog",
]
