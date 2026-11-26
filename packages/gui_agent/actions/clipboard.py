"""Sandboxed clipboard reader/writer with size caps and no event leakage."""

from __future__ import annotations

import hashlib
from typing import Protocol, runtime_checkable


@runtime_checkable
class ClipboardBackend(Protocol):
    """Protocol for reading/writing the sandbox clipboard."""

    async def read_text(self) -> str:
        """Return current clipboard text inside the sandbox."""

    async def write_text(self, text: str) -> None:
        """Write `text` to the sandbox clipboard."""


class ClipboardManager:
    """Manages bounded clipboard access without exposing raw contents in events."""

    def __init__(self, max_bytes: int = 65_536) -> None:
        if max_bytes <= 0:
            raise ValueError("max_bytes must be positive")
        self.max_bytes = max_bytes

    async def write(self, backend: ClipboardBackend, text: str) -> None:
        """Write `text` to the sandbox clipboard, rejecting oversized payloads."""
        encoded = text.encode("utf-8")
        if len(encoded) > self.max_bytes:
            raise ValueError(f"Clipboard payload exceeds {self.max_bytes} bytes limit")
        await backend.write_text(text)

    async def read(self, backend: ClipboardBackend) -> str:
        """Read clipboard text truncated to `max_bytes`."""
        text = await backend.read_text()
        encoded = text.encode("utf-8")
        if len(encoded) <= self.max_bytes:
            return text
        return encoded[: self.max_bytes].decode("utf-8", errors="ignore")

    @staticmethod
    def event_metadata(text: str) -> dict[str, object]:
        """Return redacted metadata safe for audit/event logs (never raw text)."""
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]
        return {"length": len(text), "sha256_prefix": digest, "redacted": True}


__all__ = ["ClipboardBackend", "ClipboardManager"]
