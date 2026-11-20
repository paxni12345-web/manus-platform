"""Unit tests for packages/llm/registry.py."""

from __future__ import annotations

import pytest

from packages.config.settings import Settings
from packages.llm.providers.anthropic import AnthropicProvider
from packages.llm.providers.gemini import GeminiProvider
from packages.llm.providers.mock import MockProvider
from packages.llm.providers.openai_compat import OpenAICompatProvider
from packages.llm.providers.replay import ReplayProvider
from packages.llm.registry import (
    ProviderNotFoundError,
    ProviderRegistry,
    create_default_registry,
)


@pytest.mark.unit
def test_registry_register_defaults_lists_all_builtin_providers(
    test_settings: Settings,
) -> None:
    """Default registry registers all 5 built-in providers and builds from settings."""
    reg = create_default_registry()
    assert reg.list_providers() == (
        "anthropic",
        "gemini",
        "mock",
        "openai-compat",
        "replay",
    )
    assert "openai" in reg
    assert "openai_compat" in reg

    assert isinstance(reg.get("anthropic", settings=test_settings), AnthropicProvider)
    assert isinstance(reg.get("gemini", settings=test_settings), GeminiProvider)
    assert isinstance(reg.get("openai", settings=test_settings), OpenAICompatProvider)
    assert isinstance(reg.get("mock", settings=test_settings), MockProvider)
    assert isinstance(reg.get("replay", settings=test_settings), ReplayProvider)


@pytest.mark.unit
def test_registry_custom_instances_caching_and_unknown_errors(
    test_settings: Settings,
) -> None:
    """Caches singletons, resolves models via catalog, and raises on unknown names."""
    reg = ProviderRegistry()
    mock = MockProvider(["hi"])
    reg.register("anthropic", mock)
    assert reg.get("anthropic") is mock

    with pytest.raises(ValueError, match="already registered"):
        reg.register("anthropic", MockProvider())

    reg.register_instance("gemini", MockProvider(["gem"]), override=True)
    assert reg.get_for_model("gemini-2.5-pro", settings=None).name == "mock"

    reg.unregister("gemini")
    assert not reg.has("gemini")
    with pytest.raises(ProviderNotFoundError):
        reg.get("gemini")
    with pytest.raises(ProviderNotFoundError):
        reg.get("unknown-provider", settings=test_settings)
