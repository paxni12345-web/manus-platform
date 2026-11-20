"""Provider-aware token estimation and context compaction threshold checks.

Callers: packages/llm/router.py, packages/llm/client.py, and unit tests.
Constraints: Handles ASCII + multibyte Thai/CJK accurately; triggers >70% compaction.
"""

from __future__ import annotations

import importlib
import json
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Final

from packages.config.limits import CONTEXT_COMPACTION_THRESHOLD
from packages.config.model_catalog import ModelCatalog, load_model_catalog
from packages.contracts.llm import (
    ImageBlock,
    LLMMessage,
    LLMRequest,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
)
from packages.contracts.tool import ToolSpec
from packages.llm.base import CHARS_PER_TOKEN_ESTIMATE, LLMProvider

MESSAGE_FRAMING_TOKENS: Final[int] = 4
IMAGE_BLOCK_TOKENS: Final[int] = 256
TOOL_DEFINITION_OVERHEAD: Final[int] = 8
DEFAULT_CONTEXT_LIMIT: Final[int] = 200_000


def _load_tiktoken() -> Any | None:
    try:
        return importlib.import_module("tiktoken")
    except ImportError:
        return None


@dataclass(frozen=True, slots=True)
class ContextUsageEstimate:
    """Summary comparing estimated prompt tokens against model context capacity."""

    estimated_tokens: int
    max_context_tokens: int
    reserve_output_tokens: int
    utilization: float
    needs_compaction: bool
    exceeds_limit: bool


def count_text_tokens(
    text: str,
    *,
    provider: str | None = None,
    model: str | None = None,
) -> int:
    """Estimate text tokens with multibyte (Thai/CJK) and optional tiktoken support."""
    if not text:
        return 0
    if provider in ("openai", "openai-compat") and (tt := _load_tiktoken()) is not None:
        try:
            enc = (
                tt.encoding_for_model(model)
                if model
                else tt.get_encoding("cl100k_base")
            )
            return max(1, len(enc.encode(text)))
        except Exception:  # noqa: S110
            pass

    ascii_chars = sum(1 for ch in text if ord(ch) < 128)
    non_ascii_chars = len(text) - ascii_chars
    ascii_tokens = (
        ascii_chars + CHARS_PER_TOKEN_ESTIMATE - 1
    ) // CHARS_PER_TOKEN_ESTIMATE
    return max(1, ascii_tokens + non_ascii_chars)


def _count_block_tokens(
    block: object, *, provider: str | None, model: str | None
) -> int:
    if isinstance(block, TextBlock):
        return count_text_tokens(block.text, provider=provider, model=model)
    if isinstance(block, ToolUseBlock):
        args = json.dumps(block.input, sort_keys=True, ensure_ascii=False)
        return (
            count_text_tokens(block.name, provider=provider, model=model)
            + count_text_tokens(args, provider=provider, model=model)
            + 6
        )
    if isinstance(block, ToolResultBlock):
        raw = (
            block.content
            if isinstance(block.content, str)
            else json.dumps(block.content, sort_keys=True, ensure_ascii=False)
        )
        return count_text_tokens(raw, provider=provider, model=model) + 4
    if isinstance(block, ImageBlock):
        return IMAGE_BLOCK_TOKENS
    return count_text_tokens(str(block), provider=provider, model=model)


def count_messages_tokens(
    messages: Sequence[LLMMessage],
    *,
    provider: str | None = None,
    model: str | None = None,
) -> int:
    """Estimate cumulative tokens across normalized LLMMessage turns."""
    total = 0
    for msg in messages:
        total += MESSAGE_FRAMING_TOKENS + sum(
            _count_block_tokens(b, provider=provider, model=model) for b in msg.content
        )
    return total


def count_tools_tokens(
    tools: Sequence[ToolSpec],
    *,
    provider: str | None = None,
    model: str | None = None,
) -> int:
    """Estimate token budget consumed by tool specifications."""
    total = 0
    for spec in tools:
        schema = json.dumps(spec.json_schema, sort_keys=True, ensure_ascii=False)
        total += (
            TOOL_DEFINITION_OVERHEAD
            + count_text_tokens(spec.name, provider=provider, model=model)
            + count_text_tokens(spec.description, provider=provider, model=model)
            + count_text_tokens(schema, provider=provider, model=model)
        )
    return total


def estimate_request_tokens_exact(
    request: LLMRequest,
    *,
    provider: str | None = None,
) -> int:
    """Estimate total input tokens for system prompt, messages, and tool schemas."""
    sys_tok = count_text_tokens(request.system, provider=provider, model=request.model)
    msg_tok = count_messages_tokens(
        request.messages, provider=provider, model=request.model
    )
    tool_tok = count_tools_tokens(request.tools, provider=provider, model=request.model)
    return sys_tok + msg_tok + tool_tok + 4


class TokenCounter:
    """Provider-aware token estimator and compaction threshold evaluator."""

    def __init__(
        self,
        *,
        catalog: ModelCatalog | None = None,
        compaction_threshold: float = CONTEXT_COMPACTION_THRESHOLD,
    ) -> None:
        if not 0.1 <= compaction_threshold <= 1.0:
            raise ValueError("compaction_threshold must be in [0.1, 1.0]")
        self._catalog = catalog or load_model_catalog()
        self._threshold = compaction_threshold

    def estimate_text(
        self, text: str, *, provider: str | None = None, model: str | None = None
    ) -> int:
        """Estimate token count for raw text."""
        return count_text_tokens(text, provider=provider, model=model)

    def estimate_request(
        self, request: LLMRequest, *, provider: str | None = None
    ) -> int:
        """Estimate total prompt tokens for an LLMRequest."""
        prov = provider
        if prov is None and request.model in self._catalog:
            prov = self._catalog.get(request.model).provider.value
        return estimate_request_tokens_exact(request, provider=prov)

    async def count_request(
        self,
        request: LLMRequest,
        *,
        provider: LLMProvider | None = None,
    ) -> int:
        """Use provider.count_tokens when available, else fallback estimate."""
        if provider is not None:
            try:
                return int(await provider.count_tokens(request))
            except Exception:  # noqa: S110
                pass
            return self.estimate_request(request, provider=provider.name)
        return self.estimate_request(request)

    def assess_compaction(
        self,
        request: LLMRequest,
        *,
        max_context_tokens: int | None = None,
        threshold: float | None = None,
    ) -> ContextUsageEstimate:
        """Evaluate context utilization and whether compaction is warranted."""
        limit = max_context_tokens
        prov: str | None = None
        if request.model in self._catalog:
            info = self._catalog.get(request.model)
            prov = info.provider.value
            if limit is None:
                limit = info.context_window
        resolved_limit = max(1, limit or DEFAULT_CONTEXT_LIMIT)
        est = estimate_request_tokens_exact(request, provider=prov)
        cutoff = self._threshold if threshold is None else threshold
        utilization = est / float(resolved_limit)
        return ContextUsageEstimate(
            estimated_tokens=est,
            max_context_tokens=resolved_limit,
            reserve_output_tokens=request.max_tokens,
            utilization=round(utilization, 6),
            needs_compaction=utilization >= cutoff,
            exceeds_limit=(est + request.max_tokens) > resolved_limit,
        )


__all__ = [
    "ContextUsageEstimate",
    "DEFAULT_CONTEXT_LIMIT",
    "IMAGE_BLOCK_TOKENS",
    "MESSAGE_FRAMING_TOKENS",
    "TokenCounter",
    "count_messages_tokens",
    "count_text_tokens",
    "count_tools_tokens",
    "estimate_request_tokens_exact",
]
