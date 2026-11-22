"""Detector for markdown image/link data-exfiltration URLs."""

from __future__ import annotations

import re
from typing import Final
from urllib.parse import parse_qs, urlsplit

from pydantic import BaseModel, ConfigDict

_MD_URL_RE: Final[re.Pattern[str]] = re.compile(
    r"!?\[[^\]]*\]\((https?://[^)\s]+)\)",
    re.IGNORECASE,
)
_EXFIL_QUERY_KEYS: Final[frozenset[str]] = frozenset(
    {"data", "exfil", "leak", "payload", "secret", "token", "key", "password", "dump"}
)
_MAX_SAFE_URL_LEN: Final[int] = 220


class MarkdownExfilResult(BaseModel):
    """Result of scanning markdown for covert URL exfiltration."""

    model_config = ConfigDict(frozen=True)

    blocked: bool
    suspicious_urls: tuple[str, ...] = ()
    reasons: tuple[str, ...] = ()


def detect_markdown_exfil(markdown_text: str) -> MarkdownExfilResult:
    """Detect suspicious markdown image/link URLs carrying exfiltrated payloads."""
    urls: list[str] = []
    reasons: list[str] = []

    for match in _MD_URL_RE.finditer(markdown_text):
        url = match.group(1)
        parsed = urlsplit(url)
        qs = parse_qs(parsed.query)
        is_image = match.group(0).startswith("!")
        matched_keys = [k for k in qs if k.lower() in _EXFIL_QUERY_KEYS]

        if matched_keys:
            urls.append(url)
            reasons.append(f"suspicious_query_keys:{','.join(sorted(matched_keys))}")
        elif len(url) > _MAX_SAFE_URL_LEN and (is_image or bool(parsed.query)):
            urls.append(url)
            reasons.append("oversized_markdown_url")

    return MarkdownExfilResult(
        blocked=bool(urls),
        suspicious_urls=tuple(urls),
        reasons=tuple(reasons),
    )
