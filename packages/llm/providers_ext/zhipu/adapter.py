"""LLM provider adapter using OpenAI-compatible HTTP transport."""

from __future__ import annotations

from typing import Any, Final

import httpx

from packages.llm.providers_ext import (
    OpenAICompatHTTPAdapter,
    ProviderEndpointConfig,
)

DEFAULT_ZHIPU_BASE_URL: Final[str] = "https://open.bigmodel.cn/api/paas/v4"
DEFAULT_ZHIPU_MODEL: Final[str] = "glm-4-plus"


class ZhipuProvider(OpenAICompatHTTPAdapter):
    """LLMProvider implementation for Zhipu AI."""

    def __init__(
        self,
        *,
        api_key: Any = None,
        base_url: str = DEFAULT_ZHIPU_BASE_URL,
        default_model: str = DEFAULT_ZHIPU_MODEL,
        timeout_seconds: float = 60.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        super().__init__(
            ProviderEndpointConfig(
                provider_name="zhipu",
                base_url=base_url,
                default_model=default_model,
                timeout_seconds=timeout_seconds,
                max_context_tokens=128000,
                supports_tools=True,
                supports_vision=False,
                supports_prompt_cache=False,
            ),
            api_key=api_key,
            http_client=http_client,
        )


__all__ = [
    "DEFAULT_ZHIPU_BASE_URL",
    "DEFAULT_ZHIPU_MODEL",
    "ZhipuProvider",
]
