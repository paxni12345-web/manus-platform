"""LLM provider adapter using OpenAI-compatible HTTP transport."""

from __future__ import annotations

from typing import Any, Final

import httpx

from packages.llm.providers_ext import (
    OpenAICompatHTTPAdapter,
    ProviderEndpointConfig,
)

DEFAULT_TYPHOON_BASE_URL: Final[str] = "https://api.opentyphoon.ai/v1"
DEFAULT_TYPHOON_MODEL: Final[str] = "typhoon-v2-70b-instruct"


class TyphoonProvider(OpenAICompatHTTPAdapter):
    """LLMProvider implementation for Typhoon (SCB 10X)."""

    def __init__(
        self,
        *,
        api_key: Any = None,
        base_url: str = DEFAULT_TYPHOON_BASE_URL,
        default_model: str = DEFAULT_TYPHOON_MODEL,
        timeout_seconds: float = 60.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        super().__init__(
            ProviderEndpointConfig(
                provider_name="typhoon",
                base_url=base_url,
                default_model=default_model,
                timeout_seconds=timeout_seconds,
                max_context_tokens=32768,
                supports_tools=True,
                supports_vision=False,
                supports_prompt_cache=False,
            ),
            api_key=api_key,
            http_client=http_client,
        )


__all__ = [
    "DEFAULT_TYPHOON_BASE_URL",
    "DEFAULT_TYPHOON_MODEL",
    "TyphoonProvider",
]
