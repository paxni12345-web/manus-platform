"""Named LLM provider registry with settings-based factory instantiation.

Callers: LLM router, client, evals runner, and test harnesses.
Constraints: Imports config lazily inside resolution helpers to avoid import-time I/O.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from packages.contracts.errors import ErrorCode
from packages.llm.base import LLMProvider
from packages.llm.errors import LLMError

if TYPE_CHECKING:
    from packages.config import LLMSettings, Settings
    from packages.config.model_catalog import ModelCatalog

ProviderFactory = Callable[[Any], LLMProvider]


def _normalize_provider_name(name: str) -> str:
    normalized = name.strip().lower().replace("_", "-")
    if normalized == "openai":
        return "openai-compat"
    return normalized


class ProviderNotFoundError(LLMError, LookupError):
    """Raised when requesting an unregistered LLM provider name."""

    def __init__(self, name: str) -> None:
        super().__init__(
            f"Unknown LLM provider: {name!r}",
            code=ErrorCode.VALIDATION_ERROR,
            provider=name,
            details={"provider": name},
            retryable=False,
        )


def _extract_llm_settings(settings: LLMSettings | Settings | None) -> Any:
    if settings is None:
        from packages.config import get_settings

        return get_settings().llm
    llm_attr = getattr(settings, "llm", None)
    return llm_attr if llm_attr is not None else settings


def _build_anthropic(settings: Any) -> LLMProvider:
    from packages.llm.providers.anthropic import AnthropicProvider

    return AnthropicProvider.from_settings(settings)


def _build_gemini(settings: Any) -> LLMProvider:
    from packages.llm.providers.gemini import GeminiProvider

    return GeminiProvider.from_settings(settings)


def _build_openai_compat(settings: Any) -> LLMProvider:
    from packages.llm.providers.openai_compat import OpenAICompatProvider

    return OpenAICompatProvider.from_settings(settings)


def _build_mock(_settings: Any) -> LLMProvider:
    from packages.llm.providers.mock import MockProvider

    return MockProvider()


def _build_replay(_settings: Any) -> LLMProvider:
    from packages.llm.providers.replay import ReplayProvider

    return ReplayProvider()


class ProviderRegistry:
    """Thread-safe registry mapping provider names to factories and instances."""

    def __init__(self, *, register_builtins: bool = False) -> None:
        self._factories: dict[str, ProviderFactory] = {}
        self._instances: dict[str, LLMProvider] = {}
        if register_builtins:
            self.register_defaults()

    def register_defaults(self) -> None:
        """Register built-in Anthropic, Gemini, OpenAI-compat, Mock, and Replay."""
        defaults: dict[str, ProviderFactory] = {
            "anthropic": _build_anthropic,
            "gemini": _build_gemini,
            "openai-compat": _build_openai_compat,
            "mock": _build_mock,
            "replay": _build_replay,
        }
        for name, factory in defaults.items():
            self.register(name, factory, override=True)

    def register(
        self,
        name: str,
        factory: ProviderFactory | LLMProvider,
        *,
        override: bool = False,
    ) -> None:
        """Register either a factory callable or a pre-built provider singleton."""
        key = _normalize_provider_name(name)
        if not override and (key in self._factories or key in self._instances):
            raise ValueError(f"LLM provider {key!r} is already registered")
        if isinstance(factory, LLMProvider):
            self._instances[key] = factory
            self._factories.pop(key, None)
            return
        self._factories[key] = factory
        self._instances.pop(key, None)

    def register_instance(
        self, name: str, provider: LLMProvider, *, override: bool = True
    ) -> None:
        """Register an already constructed provider instance under name."""
        key = _normalize_provider_name(name)
        if not override and key in self._instances:
            raise ValueError(f"LLM provider instance {key!r} already registered")
        self._instances[key] = provider

    def unregister(self, name: str) -> None:
        """Remove a registered provider factory and cached instance if present."""
        key = _normalize_provider_name(name)
        self._factories.pop(key, None)
        self._instances.pop(key, None)

    def has(self, name: str) -> bool:
        """Return True if a provider name is registered."""
        key = _normalize_provider_name(name)
        return key in self._factories or key in self._instances

    def __contains__(self, name: object) -> bool:
        return isinstance(name, str) and self.has(name)

    def list_providers(self) -> tuple[str, ...]:
        """Return sorted names of all registered providers."""
        return tuple(sorted({*self._factories.keys(), *self._instances.keys()}))

    def create(
        self,
        name: str,
        settings: LLMSettings | Settings | None = None,
    ) -> LLMProvider:
        """Instantiate a fresh provider or return registered singleton instance."""
        key = _normalize_provider_name(name)
        if key in self._instances and settings is None:
            return self._instances[key]
        factory = self._factories.get(key)
        if factory is None:
            if key in self._instances:
                return self._instances[key]
            raise ProviderNotFoundError(name)
        llm_settings = _extract_llm_settings(settings)
        return factory(llm_settings)

    def get(
        self,
        name: str,
        settings: LLMSettings | Settings | None = None,
    ) -> LLMProvider:
        """Return a cached provider instance, creating from settings on first use."""
        key = _normalize_provider_name(name)
        if settings is not None:
            return self.create(key, settings=settings)
        if key not in self._instances:
            self._instances[key] = self.create(key)
        return self._instances[key]

    def get_for_model(
        self,
        model_id: str,
        settings: LLMSettings | Settings | None = None,
        *,
        catalog: ModelCatalog | None = None,
    ) -> LLMProvider:
        """Resolve model_id in ModelCatalog and return its owning LLMProvider."""
        if catalog is None:
            from packages.config.model_catalog import load_model_catalog

            catalog = load_model_catalog()
        model_info = catalog.get(model_id)
        return self.get(model_info.provider.value, settings=settings)


_DEFAULT_REGISTRY: ProviderRegistry | None = None


def create_default_registry() -> ProviderRegistry:
    """Create a fresh ProviderRegistry populated with all built-in providers."""
    return ProviderRegistry(register_builtins=True)


def get_default_registry() -> ProviderRegistry:
    """Return the process-wide default ProviderRegistry singleton."""
    global _DEFAULT_REGISTRY
    if _DEFAULT_REGISTRY is None:
        _DEFAULT_REGISTRY = create_default_registry()
    return _DEFAULT_REGISTRY


def get_provider(
    name: str, settings: LLMSettings | Settings | None = None
) -> LLMProvider:
    """Convenience helper resolving a named provider from the default registry."""
    return get_default_registry().get(name, settings=settings)


__all__ = [
    "ProviderFactory",
    "ProviderNotFoundError",
    "ProviderRegistry",
    "create_default_registry",
    "get_default_registry",
    "get_provider",
]
