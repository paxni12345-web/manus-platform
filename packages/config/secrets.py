"""SecretStr loader, URL credential redaction, and non-leaking secret container.

Callers: Config settings, security secret_scrubber, and observability log redactors.
Constraints: Never expose secret values via __repr__, __str__, JSON, or error text.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path
from typing import Annotated, Any, Final, Protocol, TypeAlias
from urllib.parse import urlsplit, urlunsplit

from pydantic import BaseModel, BeforeValidator, ConfigDict, SecretStr

REDACTED_MASK: Final[str] = "**********"


def normalize_secret(value: Any) -> SecretStr | None:
    """Convert blank strings to None and wrap non-empty strings in SecretStr."""
    if value is None:
        return None
    if isinstance(value, SecretStr):
        return value if value.get_secret_value().strip() else None
    if isinstance(value, str):
        return SecretStr(value) if value.strip() else None
    raise ValueError("Secret value must be a string, SecretStr, or None")


OptionalSecret: TypeAlias = Annotated[
    SecretStr | None, BeforeValidator(normalize_secret)
]


def has_secret(secret: SecretStr | None) -> bool:
    """Return True when secret is configured and contains non-whitespace characters."""
    return secret is not None and bool(secret.get_secret_value().strip())


def reveal_secret(secret: SecretStr | None) -> str | None:
    """Explicitly unwrap a SecretStr, returning None if unset or blank."""
    if secret is None:
        return None
    raw = secret.get_secret_value()
    return raw if raw.strip() else None


def mask_secret(value: str | SecretStr | None) -> str:
    """Return a fixed redaction mask for non-empty secrets without revealing length."""
    if isinstance(value, SecretStr):
        return REDACTED_MASK if has_secret(value) else ""
    if isinstance(value, str) and value.strip():
        return REDACTED_MASK
    return ""


def redact_url_credentials(url: str) -> str:
    """Mask any userinfo password in a DSN/URL while preserving host and path."""
    if "@" not in url:
        return url
    parts = urlsplit(url)
    if parts.password is None:
        return url
    user = parts.username or ""
    host = parts.hostname or ""
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"
    port = f":{parts.port}" if parts.port is not None else ""
    netloc = f"{user}:***@{host}{port}"
    return urlunsplit((parts.scheme, netloc, parts.path, parts.query, parts.fragment))


def load_secret_from_env(
    env_var: str,
    *,
    environ: Mapping[str, str] | None = None,
    allow_file_env: bool = True,
) -> SecretStr | None:
    """Load a secret from env_var or optional {env_var}_FILE path into SecretStr."""
    env = os.environ if environ is None else environ
    raw_value = env.get(env_var)
    if raw_value is not None and raw_value.strip():
        return SecretStr(raw_value)

    if allow_file_env:
        file_var = f"{env_var}_FILE"
        file_path_str = env.get(file_var)
        if file_path_str is not None and file_path_str.strip():
            secret_path = Path(file_path_str.strip())
            if not secret_path.is_file():
                raise ValueError(f"Secret file referenced by {file_var} does not exist")
            content = secret_path.read_text(encoding="utf-8").rstrip("\r\n")
            return SecretStr(content) if content.strip() else None

    return None


class SecretProvider(Protocol):
    """Protocol for secret retrieval backends (env, file, or secret manager)."""

    def get_secret(self, name: str) -> SecretStr | None:
        """Return a SecretStr for name if configured, else None."""

    def require_secret(self, name: str) -> SecretStr:
        """Return a SecretStr for name or raise ValueError if missing."""


class EnvSecretLoader:
    """Environment-backed SecretProvider supporting optional *_FILE secret mounts."""

    def __init__(
        self,
        environ: Mapping[str, str] | None = None,
        *,
        allow_file_env: bool = True,
    ) -> None:
        self._environ = environ
        self._allow_file_env = allow_file_env

    def get_secret(self, name: str) -> SecretStr | None:
        """Fetch an optional secret from the configured environment mapping."""
        return load_secret_from_env(
            name,
            environ=self._environ,
            allow_file_env=self._allow_file_env,
        )

    def require_secret(self, name: str) -> SecretStr:
        """Fetch a required secret or raise ValueError naming only the missing key."""
        secret = self.get_secret(name)
        if secret is None or not secret.get_secret_value().strip():
            raise ValueError(f"Missing required secret: {name}")
        return secret


class SecretsConfig(BaseModel):
    """Immutable secret bundle whose repr/str/JSON never expose plaintext values."""

    model_config = ConfigDict(frozen=True)

    jwt_secret: OptionalSecret = None
    oauth_google_client_secret: OptionalSecret = None
    oauth_github_client_secret: OptionalSecret = None
    billing_webhook_secret: OptionalSecret = None
    postgres_password: OptionalSecret = None
    redis_password: OptionalSecret = None
    s3_access_key_id: OptionalSecret = None
    s3_secret_access_key: OptionalSecret = None
    anthropic_api_key: OptionalSecret = None
    gemini_api_key: OptionalSecret = None
    openai_api_key: OptionalSecret = None
    searxng_secret_key: OptionalSecret = None
    brave_search_api_key: OptionalSecret = None
    tavily_api_key: OptionalSecret = None
    serper_api_key: OptionalSecret = None
    sandbox_token_secret: OptionalSecret = None
    e2b_api_key: OptionalSecret = None
    fly_api_token: OptionalSecret = None
    sentry_dsn: OptionalSecret = None

    def __str__(self) -> str:
        return self.__repr__()

    def redacted_summary(self) -> dict[str, str]:
        """Return a log-safe map indicating which secrets are configured."""
        return {
            name: "<set>" if has_secret(getattr(self, name)) else "<unset>"
            for name in type(self).model_fields
        }

    def non_empty_values(self) -> tuple[str, ...]:
        """Return distinct raw secret values for runtime log/output scrubbing."""
        seen: list[str] = []
        for name in type(self).model_fields:
            raw = reveal_secret(getattr(self, name))
            if raw is not None and raw not in seen:
                seen.append(raw)
        return tuple(seen)

    @classmethod
    def from_env(
        cls,
        environ: Mapping[str, str] | None = None,
        *,
        allow_file_env: bool = True,
    ) -> SecretsConfig:
        """Populate SecretsConfig from environment variables or *_FILE paths."""
        loader = EnvSecretLoader(environ=environ, allow_file_env=allow_file_env)
        values = {name: loader.get_secret(name.upper()) for name in cls.model_fields}
        return cls(**values)

    @classmethod
    def from_sources(cls, *sources: Any, **explicit: Any) -> SecretsConfig:
        """Populate SecretsConfig from explicit fields and attribute-bearing groups."""
        for name in cls.model_fields:
            explicit.setdefault(
                name,
                next((getattr(s, name) for s in sources if hasattr(s, name)), None),
            )
        return cls(**explicit)

    @classmethod
    def from_settings(cls, settings: Any) -> SecretsConfig:
        """Collect secret fields from grouped platform Settings."""
        return cls.from_sources(
            settings.auth,
            settings.s3,
            settings.llm,
            settings.search,
            settings.sandbox,
            settings.observability,
            postgres_password=settings.db.password,
            redis_password=settings.redis.password,
            sandbox_token_secret=settings.sandbox.token_secret,
        )


def find_missing_values(required: Mapping[str, Any]) -> list[str]:
    """Return keys whose SecretStr or string value is unset or blank."""
    missing: list[str] = []
    for key, value in required.items():
        if isinstance(value, str):
            if not value.strip():
                missing.append(key)
        elif not has_secret(value):
            missing.append(key)
    return missing


__all__ = [
    "REDACTED_MASK",
    "EnvSecretLoader",
    "OptionalSecret",
    "SecretProvider",
    "SecretsConfig",
    "find_missing_values",
    "has_secret",
    "load_secret_from_env",
    "mask_secret",
    "normalize_secret",
    "redact_url_credentials",
    "reveal_secret",
]
