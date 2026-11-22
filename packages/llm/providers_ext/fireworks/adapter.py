"""Fireworks AI LLM provider adapter using OpenAI-compatible HTTP transport.

Callers: ProviderRegistry, router, and unit tests.
Constraints: Never logs API keys; supports chat, stream, and count_tokens.
"""

from __future__ import annotations

from typing import Any, Final

import httpx

from packages.llm.providers_ext import OpenAICompatHTTPAdapter, ProviderEndpointConfig

DEFAULT_FIREWORKS_BASE_URL: Final[str] = "https://api.fireworks.ai/inference/v1"
DEFAULT_FIREWORKS_MODEL: Final[str] = (
    "accounts/fireworks/models/llama-v3p3-70b-instruct"
)


class FireworksProvider(OpenAICompatHTTPAdapter):
    """LLMProvider implementation for Fireworks AI inference API."""

    def __init__(
        self,
        *,
        api_key: Any = None,
        base_url: str = DEFAULT_FIREWORKS_BASE_URL,
        default_model: str = DEFAULT_FIREWORKS_MODEL,
        timeout_seconds: float = 60.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        super().__init__(
            ProviderEndpointConfig(
                provider_name="fireworks",
                base_url=base_url,
                default_model=default_model,
                timeout_seconds=timeout_seconds,
                max_context_tokens=131_072,
                supports_tools=True,
                supports_vision=True,
                supports_prompt_cache=True,
            ),
            api_key=api_key,
            http_client=http_client,
        )


__all__ = [
    "DEFAULT_FIREWORKS_BASE_URL",
    "DEFAULT_FIREWORKS_MODEL",
    "FireworksProvider",
]
