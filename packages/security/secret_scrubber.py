"""Secret and credential scrubber for logs, tool outputs, events, and errors.

Callers: Observability logging, tool executor, browser_type, audit, and security.
Constraints: Masks provider keys, JWTs, PEM blocks, DB/Redis DSNs, and SEARXNG_URL.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any, Final
from urllib.parse import urlsplit

from packages.config.secrets import REDACTED_MASK, SecretsConfig, redact_url_credentials

_SENSITIVE_KEY_NAMES: Final[frozenset[str]] = frozenset(
    {
        "api_key",
        "apikey",
        "authorization",
        "auth_token",
        "access_token",
        "refresh_token",
        "client_secret",
        "password",
        "passwd",
        "secret",
        "secret_key",
        "searxng_url",
        "searxng_secret_key",
        "sandbox_token_secret",
        "token",
        "x-api-key",
    }
)

_CREDENTIAL_URL_RE: Final[re.Pattern[str]] = re.compile(
    r"(?:postgres(?:ql)?(?:\+\w+)?|rediss?|amqps?|mysql(?:\+\w+)?|https?)://"
    r"[^\s:/?#\"'<>]*:[^\s@\"'<>]+@[^\s\"'<>]+",
    re.IGNORECASE,
)
_PEM_KEY_RE: Final[re.Pattern[str]] = re.compile(
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----"
)
_BEARER_JWT_RE: Final[re.Pattern[str]] = re.compile(
    r"\bBearer\s+[A-Za-z0-9_.\-+/=]{4,}",
    re.IGNORECASE,
)
_RAW_JWT_RE: Final[re.Pattern[str]] = re.compile(
    r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{3,}\.[A-Za-z0-9_-]{3,}\b"
)
_PROVIDER_TOKEN_RE: Final[re.Pattern[str]] = re.compile(
    r"\b(?:"
    r"sk-ant-[A-Za-z0-9_-]{10,}|"
    r"sk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{16,}|"
    r"AIza[0-9A-Za-z_-]{20,}|"
    r"gh[pousr]_[A-Za-z0-9_]{16,}|"
    r"github_pat_[A-Za-z0-9_]{20,}|"
    r"tvly-[A-Za-z0-9_-]{16,}|"
    r"BSA[A-Za-z0-9_-]{16,}|"
    r"AKIA[0-9A-Z]{16}"
    r")\b"
)
_KV_SECRET_RE: Final[re.Pattern[str]] = re.compile(
    r"(?i)(\b(?:searxng_url|searxng_secret_key|serper_api_key|brave_search_api_key|"
    r"tavily_api_key|anthropic_api_key|openai_api_key|gemini_api_key|jwt_secret|"
    r"x-api-key|api[_-]?key|secret[_-]?key|client[_-]?secret|access[_-]?token|"
    r"password)\b\s*[:=]\s*['\"]?)([^\s'\",;}{]+)"
)


class SecretScrubber:
    """Configurable scrubber combining regex patterns and runtime secret literals."""

    def __init__(
        self,
        *,
        secrets_config: SecretsConfig | None = None,
        searxng_url: str | None = None,
        extra_secrets: Iterable[str] = (),
        mask: str = REDACTED_MASK,
    ) -> None:
        self._mask = mask
        literals: list[str] = []
        if secrets_config is not None:
            literals.extend(secrets_config.non_empty_values())
        if searxng_url and searxng_url.strip():
            clean_url = searxng_url.strip().rstrip("/")
            literals.append(clean_url)
            parsed = urlsplit(clean_url)
            if parsed.netloc:
                literals.append(parsed.netloc)
        for item in extra_secrets:
            if item and len(item.strip()) >= 4:
                literals.append(item.strip())
        self._literals: tuple[str, ...] = tuple(
            sorted(set(literals), key=len, reverse=True)
        )

    def scrub_text(self, text: str) -> str:
        """Mask known secret patterns, DSN passwords, and configured literals."""
        if not text:
            return text
        out = text
        for literal in self._literals:
            if literal in out:
                out = out.replace(literal, self._mask)
        out = _PEM_KEY_RE.sub(self._mask, out)
        out = _CREDENTIAL_URL_RE.sub(
            lambda m: redact_url_credentials(m.group(0)),
            out,
        )
        out = _BEARER_JWT_RE.sub(f"Bearer {self._mask}", out)
        out = _RAW_JWT_RE.sub(self._mask, out)
        out = _PROVIDER_TOKEN_RE.sub(self._mask, out)
        out = _KV_SECRET_RE.sub(rf"\1{self._mask}", out)
        return out

    def scrub_value(self, value: Any, *, key_hint: str | None = None) -> Any:
        """Recursively scrub strings, mappings, and sequences safely."""
        if key_hint is not None and key_hint.lower() in _SENSITIVE_KEY_NAMES:
            if isinstance(value, str):
                return self._mask if value.strip() else value
            if value is not None:
                return self._mask
        if isinstance(value, str):
            return self.scrub_text(value)
        if isinstance(value, Mapping):
            return {k: self.scrub_value(v, key_hint=str(k)) for k, v in value.items()}
        if isinstance(value, list):
            return [self.scrub_value(item) for item in value]
        if isinstance(value, tuple):
            return tuple(self.scrub_value(item) for item in value)
        return value


_DEFAULT_SCRUBBER: Final[SecretScrubber] = SecretScrubber()


def scrub_secrets(
    text: str,
    *,
    secrets_config: SecretsConfig | None = None,
    searxng_url: str | None = None,
    extra_secrets: Iterable[str] = (),
) -> str:
    """Scrub secret tokens, credentials, and private keys from a text string."""
    if secrets_config is None and searxng_url is None and not extra_secrets:
        return _DEFAULT_SCRUBBER.scrub_text(text)
    scrubber = SecretScrubber(
        secrets_config=secrets_config,
        searxng_url=searxng_url,
        extra_secrets=extra_secrets,
    )
    return scrubber.scrub_text(text)


def scrub_structure(
    value: Any,
    *,
    secrets_config: SecretsConfig | None = None,
    searxng_url: str | None = None,
    extra_secrets: Iterable[str] = (),
) -> Any:
    """Recursively scrub secrets from dicts, lists, and strings."""
    if secrets_config is None and searxng_url is None and not extra_secrets:
        return _DEFAULT_SCRUBBER.scrub_value(value)
    scrubber = SecretScrubber(
        secrets_config=secrets_config,
        searxng_url=searxng_url,
        extra_secrets=extra_secrets,
    )
    return scrubber.scrub_value(value)


__all__ = [
    "SecretScrubber",
    "scrub_secrets",
    "scrub_structure",
]
