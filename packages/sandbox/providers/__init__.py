"""Sandbox provider factory and registry selecting Docker by default (ADR-005).

Callers: Sandbox manager, warm pool, worker lifecycle, and unit tests.
Constraints: Reads SANDBOX_PROVIDER from settings/env ('docker'); lazy loading.
"""

from __future__ import annotations

import importlib
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from packages.config import SandboxProviderName, Settings, get_settings
from packages.sandbox.providers.base import SandboxProvider, SandboxProviderError

if TYPE_CHECKING:
    from packages.sandbox.providers.docker import DockerProvider
    from packages.sandbox.providers.e2b import E2BProvider
    from packages.sandbox.providers.fake import FakeProvider
    from packages.sandbox.providers.firecracker import FirecrackerProvider
    from packages.sandbox.providers.fly import FlyProvider
    from packages.sandbox.providers.gvisor_docker import GVisorDockerProvider
    from packages.sandbox.providers.k8s import KubernetesProvider

ProviderFactory = Callable[[Settings], SandboxProvider]

_PROVIDER_MODULES: dict[str, tuple[str, str]] = {
    "docker": ("packages.sandbox.providers.docker", "DockerProvider"),
    "fake": ("packages.sandbox.providers.fake", "FakeProvider"),
    "e2b": ("packages.sandbox.providers.e2b", "E2BProvider"),
    "fly": ("packages.sandbox.providers.fly", "FlyProvider"),
    "firecracker": ("packages.sandbox.providers.firecracker", "FirecrackerProvider"),
    "k8s": ("packages.sandbox.providers.k8s", "KubernetesProvider"),
    "gvisor_docker": (
        "packages.sandbox.providers.gvisor_docker",
        "GVisorDockerProvider",
    ),
}
_CUSTOM_PROVIDERS: dict[str, ProviderFactory] = {}


def _load_builtin_cls(name: str) -> Any:
    mod_path, attr = _PROVIDER_MODULES[name]
    mod = importlib.import_module(mod_path)
    return getattr(mod, attr)


def register_provider(name: str, factory: ProviderFactory) -> None:
    """Register or override a named SandboxProvider factory."""
    key = name.strip().lower()
    if not key:
        raise ValueError("Provider name must not be empty")
    _CUSTOM_PROVIDERS[key] = factory


def create_provider(
    provider_name: SandboxProviderName | str | None = None,
    *,
    settings: Settings | None = None,
) -> SandboxProvider:
    """Instantiate the configured SandboxProvider (defaults to hardened Docker)."""
    cfg = settings or get_settings()
    raw = provider_name if provider_name is not None else cfg.sandbox.provider
    name = raw.strip().lower() or "docker"
    if name in _CUSTOM_PROVIDERS:
        return _CUSTOM_PROVIDERS[name](cfg)
    if name in _PROVIDER_MODULES:
        cls = _load_builtin_cls(name)
        provider: SandboxProvider = cls(settings=cfg)
        return provider
    raise SandboxProviderError(f"Unsupported sandbox provider: {name!r}")


def get_provider(settings: Settings | None = None) -> SandboxProvider:
    """Return the active SandboxProvider configured in platform settings."""
    return create_provider(settings=settings)


def __getattr__(name: str) -> Any:
    for mod_key, (_, attr) in _PROVIDER_MODULES.items():
        if name == attr:
            return _load_builtin_cls(mod_key)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "DockerProvider",
    "E2BProvider",
    "FakeProvider",
    "FirecrackerProvider",
    "FlyProvider",
    "GVisorDockerProvider",
    "KubernetesProvider",
    "ProviderFactory",
    "SandboxProvider",
    "SandboxProviderError",
    "create_provider",
    "get_provider",
    "register_provider",
]
