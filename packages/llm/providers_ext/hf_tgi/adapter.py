"""LLM provider adapter using OpenAI-compatible HTTP transport."""

from __future__ import annotations

from typing import Any, Final

import httpx

from packages.llm.providers_ext import (
    OpenAICompatHTTPAdapter,
    ProviderEndpointConfig,
)

DEFAULT_HF_TGI_BASE_URL: Final[str] = "https://api-inference.huggingface.co/v1"
DEFAULT_HF_TGI_MODEL: Final[str] = "meta-llama/Meta-Llama-3-70B-Instruct"


class HfTgiProvider(OpenAICompatHTTPAdapter):
    """LLMProvider implementation for HF Text Generation Inference."""

    def __init__(
        self,
        *,
        api_key: Any = None,
        base_url: str = DEFAULT_HF_TGI_BASE_URL,
        default_model: str = DEFAULT_HF_TGI_MODEL,
        timeout_seconds: float = 60.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        super().__init__(
            ProviderEndpointConfig(
                provider_name="hf_tgi",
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
    "DEFAULT_HF_TGI_BASE_URL",
    "DEFAULT_HF_TGI_MODEL",
    "HfTgiProvider",
]
