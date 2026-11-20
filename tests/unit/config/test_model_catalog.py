"""Unit tests for YAML model catalog loading, lookup, role filtering, and cost math.

Target: packages/config/model_catalog.py and packages/config/model_catalog.yaml.
Constraints: Verifies UnknownModelError on missing ID and exact Decimal pricing.
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from packages.config.model_catalog import (
    ModelInfo,
    ModelProvider,
    ModelRole,
    UnknownModelError,
    load_model_catalog,
)
from packages.contracts.errors import AppError, ErrorCode

pytestmark = pytest.mark.unit


def test_default_catalog_covers_all_providers_and_roles() -> None:
    """Bundled model_catalog.yaml loads all three providers and all four roles."""
    catalog = load_model_catalog()
    assert len(catalog) >= 6
    assert "claude-sonnet-4-6" in catalog
    assert "gemini-2.5-flash" in catalog
    assert "gpt-4o" in catalog

    for provider in ModelProvider:
        assert len(catalog.find_by_provider(provider)) >= 1
    for role in ModelRole:
        assert len(catalog.find_by_role(role)) >= 1

    sonnet = catalog.get("claude-sonnet-4-6")
    assert sonnet.provider == ModelProvider.anthropic
    assert sonnet.supports_tools is True
    assert sonnet.context_window == 200_000
    assert ModelRole.executor in sonnet.role_tags
    assert catalog.find_by_provider("openai_compat") == catalog.find_by_provider(
        ModelProvider.openai_compat
    )


def test_unknown_model_raises_structured_error() -> None:
    """Unknown model ID raises UnknownModelError (AppError + LookupError)."""
    catalog = load_model_catalog()
    with pytest.raises(UnknownModelError) as exc_info:
        catalog.get("nonexistent-model-999")

    assert isinstance(exc_info.value, AppError)
    assert isinstance(exc_info.value, LookupError)
    assert exc_info.value.code == ErrorCode.VALIDATION_ERROR
    assert "nonexistent-model-999" in str(exc_info.value)


def test_calculate_cost_usd_uses_exact_decimal_arithmetic() -> None:
    """Cost calculation includes input, output, cache read, and cache write."""
    catalog = load_model_catalog()
    # claude-sonnet-4-6: in=3.00, out=15.00, read=0.30, write=3.75 / 1M
    cost = catalog.calculate_cost_usd(
        "claude-sonnet-4-6",
        tokens_in=100_000,
        tokens_out=20_000,
        cache_read_tokens=500_000,
        cache_write_tokens=40_000,
    )
    # 0.30 + 0.30 + 0.15 + 0.15 = 0.900000
    assert isinstance(cost, Decimal)
    assert cost == Decimal("0.900000")

    with pytest.raises(ValueError, match="non-negative"):
        catalog.calculate_cost_usd("claude-sonnet-4-6", tokens_in=-1)


def test_model_info_rejects_float_prices_and_duplicate_yaml_ids(
    tmp_path: Path,
) -> None:
    """ModelInfo rejects float pricing and loader rejects duplicate model IDs."""
    with pytest.raises(ValidationError):
        ModelInfo(
            id="bad-float-model",
            provider=ModelProvider.anthropic,
            context_window=10_000,
            price_in_per_mtok=1.5,  # type: ignore[arg-type]
            price_out_per_mtok=Decimal("2.0"),
            role_tags=(ModelRole.executor,),
        )

    dup_yaml = tmp_path / "dup.yaml"
    dup_yaml.write_text(
        """
version: 1
models:
  - id: dup-model
    provider: anthropic
    context_window: 100000
    price_in_per_mtok: "1.00"
    price_out_per_mtok: "2.00"
    role_tags: [executor]
  - id: dup-model
    provider: gemini
    context_window: 100000
    price_in_per_mtok: "1.00"
    price_out_per_mtok: "2.00"
    role_tags: [summarizer]
""",
        encoding="utf-8",
    )
    with pytest.raises(ValidationError, match="Duplicate model id"):
        load_model_catalog(dup_yaml)
