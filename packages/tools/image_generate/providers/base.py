"""ImageProvider protocol and normalized generated image container.

Callers: image_generate providers and tool.
Constraints: Keys stay server-side; never expose API keys in errors or sandbox.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


class ImageProviderError(RuntimeError):
    """Normalized provider failure with optional HTTP status code."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        retryable: bool = False,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.retryable = retryable


@dataclass(frozen=True, slots=True)
class GeneratedImage:
    """Raw generated image bytes and metadata."""

    data: bytes
    mime: str = "image/png"
    revised_prompt: str | None = None


@runtime_checkable
class ImageProvider(Protocol):
    """Server-side image generation provider interface."""

    async def generate(
        self,
        prompt: str,
        *,
        size: str = "1024x1024",
        n: int = 1,
        style: str | None = None,
    ) -> list[GeneratedImage]:
        """Generate up to n images for prompt."""
