"""Secret-scrubbed HAR network trace recorder for debug and replay.

Callers: browser_controller, recordings router, and unit tests.
Constraints: Redacts Authorization, Cookie, Set-Cookie, and API key headers; <130 LOC.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

_SENSITIVE_HEADERS = frozenset(
    {
        "authorization",
        "proxy-authorization",
        "cookie",
        "set-cookie",
        "x-api-key",
        "x-auth-token",
    }
)


def scrub_headers(headers: list[dict[str, str]]) -> list[dict[str, str]]:
    """Return a copy of HAR headers with sensitive values redacted."""
    cleaned: list[dict[str, str]] = []
    for h in headers:
        name = str(h.get("name", ""))
        val = (
            "[REDACTED]"
            if name.lower() in _SENSITIVE_HEADERS
            else str(h.get("value", ""))
        )
        cleaned.append({"name": name, "value": val})
    return cleaned


@dataclass
class HarRecorder:
    """Records HTTP Archive (HAR 1.2) entries with sensitive headers scrubbed."""

    entries: list[dict[str, Any]] = field(default_factory=list)

    def record_entry(
        self,
        *,
        method: str,
        url: str,
        status: int,
        request_headers: list[dict[str, str]] | None = None,
        response_headers: list[dict[str, str]] | None = None,
        time_ms: float = 0.0,
    ) -> dict[str, Any]:
        """Append one scrubbed HAR entry."""
        entry = {
            "time": round(time_ms, 2),
            "request": {
                "method": method.upper(),
                "url": url,
                "headers": scrub_headers(request_headers or []),
            },
            "response": {
                "status": status,
                "headers": scrub_headers(response_headers or []),
            },
        }
        self.entries.append(entry)
        return entry

    def to_har(self) -> dict[str, Any]:
        """Build a valid HAR 1.2 dictionary."""
        return {
            "log": {
                "version": "1.2",
                "creator": {"name": "manus-sandbox", "version": "1.0"},
                "entries": list(self.entries),
            }
        }

    def save(self, path: Path) -> Path:
        """Write scrubbed HAR JSON to `path`."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_har(), indent=2), encoding="utf-8")
        return path
