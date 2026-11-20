"""Grouped Pydantic BaseSettings with env mapping and fail-fast startup checks.

Callers: config.__init__, db, observability, security, llm, apps.
Constraints: Rejects missing DATABASE_URL, missing prod secrets, and prod bypass.
"""

from __future__ import annotations

from collections.abc import Iterable
from functools import lru_cache
from typing import Annotated, Any, ClassVar, Literal, TypeAlias

import pydantic as pd
import pydantic_settings as pds

import packages.config.limits as lim
import packages.config.model_catalog as mc
import packages.config.secrets as sec
from packages.config.feature_flags import FeatureFlags

AppEnv: TypeAlias = Literal["development", "test", "staging", "production"]
Locale: TypeAlias = Literal["th", "en"]
SandboxProviderName: TypeAlias = Literal["docker", "e2b", "fly"]
LLMProviderName: TypeAlias = Literal["anthropic", "gemini", "openai-compat"]
LogLevel: TypeAlias = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
LogFormat: TypeAlias = Literal["json", "console"]


def _csv(v: Any) -> Any:
    if isinstance(v, str) and (s := v.strip())[:1] != "[":
        return [p.strip() for p in s.split(",") if p.strip()]
    return [] if v == "" else v


_BV = pd.BeforeValidator
_none = _BV(lambda v: None if isinstance(v, str) and not v.strip() else v)
_OptUrl: TypeAlias = Annotated[pd.AnyHttpUrl | None, _none]
_OptStr: TypeAlias = Annotated[str | None, _none]
_StrList: TypeAlias = Annotated[list[str], pds.NoDecode, _BV(_csv)]
_Src: TypeAlias = pds.PydanticBaseSettingsSource
_dash = _BV(lambda v: v.replace("_", "-") if isinstance(v, str) else v)
_upper = _BV(lambda v: v.strip().upper() if isinstance(v, str) else v)


class _GroupBase(pd.BaseModel):
    model_config = pd.ConfigDict(frozen=True)


class _DsnGroup(_GroupBase):
    _url_env: ClassVar[str] = "URL"
    url: str = ""
    host: str = "localhost"
    password: sec.OptionalSecret = None

    @pd.model_validator(mode="after")
    def _require_url(self) -> _DsnGroup:
        if not self.url.strip():
            raise ValueError(f"{self._url_env} is required and must not be empty")
        return self

    def __repr_args__(self) -> Iterable[tuple[str | None, Any]]:
        for k, v in super().__repr_args__():
            yield (k, sec.redact_url_credentials(v) if k == "url" else v)


class DatabaseSettings(_DsnGroup):
    """PostgreSQL connection URL and SQLAlchemy async pool configuration."""

    _url_env: ClassVar[str] = "DATABASE_URL"
    port: int = pd.Field(default=5432, ge=1, le=65535)
    name: str = "manus_platform"
    user: str = "manus"
    pool_size: int = pd.Field(default=10, ge=1, le=200)
    max_overflow: int = pd.Field(default=20, ge=0, le=200)
    pool_timeout_seconds: float = pd.Field(default=30.0, gt=0)
    echo: bool = False


class RedisSettings(_DsnGroup):
    """Redis Streams queue, lock, and Pub/Sub connection configuration."""

    _url_env: ClassVar[str] = "REDIS_URL"
    url: str = "redis://localhost:6379/0"
    port: int = pd.Field(default=6379, ge=1, le=65535)
    max_connections: int = pd.Field(default=50, ge=1)


class S3Settings(_GroupBase):
    """Object storage (S3 / R2 / MinIO) bucket and credential settings."""

    endpoint_url: _OptStr = "http://localhost:9000"
    region: str = "us-east-1"
    bucket: str = "manus-artifacts"
    access_key_id: sec.OptionalSecret = None
    secret_access_key: sec.OptionalSecret = None
    use_path_style: bool = True
    presign_ttl_seconds: int = pd.Field(default=900, gt=0)


class LLMSettings(_GroupBase):
    """LLM provider API keys and default role-based model routing IDs."""

    primary_provider: Annotated[LLMProviderName, _dash] = "anthropic"
    anthropic_api_key: sec.OptionalSecret = None
    gemini_api_key: sec.OptionalSecret = None
    openai_api_key: sec.OptionalSecret = None
    openai_base_url: _OptUrl = None
    default_planner_model: str = "claude-sonnet-4-6"
    default_executor_model: str = "claude-sonnet-4-6"
    default_summarizer_model: str = "claude-haiku-4-5"
    default_judge_model: str = "claude-opus-4-6"

    def model_for_role(self, role: mc.ModelRole | str) -> mc.ModelInfo:
        """Look up configured default ModelInfo for an execution role."""
        r = mc.ModelRole(str(role)).value
        return mc.load_model_catalog().get(str(getattr(self, f"default_{r}_model")))


class SearchSettings(_GroupBase):
    """Admin-only self-hosted SearXNG and fallback search provider settings."""

    searxng_url: _OptUrl = None
    searxng_lang: str = "th-TH"
    searxng_categories: str = "general"
    searxng_secret_key: sec.OptionalSecret = None
    brave_search_api_key: sec.OptionalSecret = None
    tavily_api_key: sec.OptionalSecret = None
    serper_api_key: sec.OptionalSecret = None
    enable_ddg_fallback: bool = True
    timeout_s: float = pd.Field(default=10.0, gt=0)


class SandboxSettings(_GroupBase):
    """Sandbox provider selection (Docker default) and TTL/remote settings."""

    provider: SandboxProviderName = "docker"
    docker_image: str = "manus-sandbox:latest"
    docker_network: str = "manus_sandbox_net"
    idle_ttl_seconds: int = pd.Field(default=lim.SANDBOX_IDLE_TTL_SECONDS, gt=0)
    hard_ttl_seconds: int = pd.Field(default=lim.SANDBOX_HARD_TTL_SECONDS, gt=0)
    warm_pool_size: int = pd.Field(default=2, ge=0, le=20)
    token_secret: sec.OptionalSecret = None
    e2b_api_key: sec.OptionalSecret = None
    fly_api_token: sec.OptionalSecret = None
    fly_app_name: _OptStr = None

    @pd.model_validator(mode="after")
    def _check_ttls(self) -> SandboxSettings:
        if self.hard_ttl_seconds < self.idle_ttl_seconds:
            raise ValueError("hard_ttl_seconds must be >= idle_ttl_seconds")
        return self


class AuthSettings(_GroupBase):
    """JWT, OAuth PKCE, billing webhook, and dev-only bypass configuration."""

    jwt_secret: sec.OptionalSecret = None
    jwt_access_ttl_seconds: int = pd.Field(default=900, gt=0)
    jwt_refresh_ttl_seconds: int = pd.Field(default=2_592_000, gt=0)
    oauth_google_client_id: _OptStr = None
    oauth_google_client_secret: sec.OptionalSecret = None
    oauth_github_client_id: _OptStr = None
    oauth_github_client_secret: sec.OptionalSecret = None
    billing_webhook_secret: sec.OptionalSecret = None
    dev_single_user_bypass: bool = False


class ObservabilitySettings(_GroupBase):
    """Logging, OpenTelemetry OTLP exporter, and Sentry DSN settings."""

    log_level: Annotated[LogLevel, _upper] = "INFO"
    log_format: LogFormat = "json"
    otel_exporter_otlp_endpoint: _OptUrl = None
    sentry_dsn: sec.OptionalSecret = None


class _FlatSrc(_Src):
    def __init__(self, cls: type[pds.BaseSettings], inner: _Src) -> None:
        super().__init__(cls)
        self._inner = inner

    def get_field_value(self, field: Any, field_name: str) -> tuple[Any, str, bool]:
        return self._inner.get_field_value(field, field_name)

    @staticmethod
    @lru_cache(maxsize=1)
    def _map(cls: type[pds.BaseSettings]) -> dict[str, list[tuple[str, str]]]:
        skip = {"url", "host", "port", "password", "token_secret"}
        out: dict[str, list[tuple[str, str]]] = {
            "database_url": [("db", "url")],
            "postgres_db": [("db", "name")],
            "search_timeout_seconds": [("search", "timeout_s")],
        }
        for k in ("host", "port", "user", "password"):
            out[f"postgres_{k}"] = [("db", k)]
        for g, fi in cls.model_fields.items():
            if isinstance(ann := fi.annotation, type) and issubclass(ann, pd.BaseModel):
                for f in ann.model_fields:
                    if g == "features" and f == "overrides":
                        continue
                    k = f"feature_{f}_enabled" if g == "features" else f"{g}_{f}"
                    out.setdefault(k, []).append((g, f))
                    if g not in ("db", "redis", "s3", "features") and f not in skip:
                        out.setdefault(f, []).append((g, f))
        return out

    def __call__(self) -> dict[str, Any]:
        merged: dict[str, Any] = {}
        raw = getattr(self._inner, "init_kwargs", getattr(self._inner, "env_vars", {}))
        for k, v in raw.items():
            for grp, sub in self._map(self.settings_cls).get(k.lower(), ()):
                merged.setdefault(grp, {})[sub] = v
        for k, v in self._inner().items():
            if isinstance(cur := merged.get(k), dict) and isinstance(v, dict):
                v = {**cur, **v}
            merged[k] = v
        return merged


class Settings(pds.BaseSettings):
    """Top-level platform settings grouped by subsystem with startup validation."""

    model_config = pds.SettingsConfigDict(
        env_file=".env", env_nested_delimiter="__", extra="ignore", frozen=True
    )
    app_env: AppEnv = "development"
    app_name: str = "manus-platform"
    api_host: str = "127.0.0.1"
    api_port: int = pd.Field(default=8000, ge=1, le=65535)
    api_base_url: str = "http://localhost:8000"
    web_base_url: str = "http://localhost:3000"
    cors_origins: _StrList = pd.Field(default_factory=lambda: ["http://localhost:3000"])
    default_locale: Locale = "th"
    db: DatabaseSettings = pd.Field(default_factory=DatabaseSettings)
    redis: RedisSettings = pd.Field(default_factory=RedisSettings)
    s3: S3Settings = pd.Field(default_factory=S3Settings)
    llm: LLMSettings = pd.Field(default_factory=LLMSettings)
    search: SearchSettings = pd.Field(default_factory=SearchSettings)
    sandbox: SandboxSettings = pd.Field(default_factory=SandboxSettings)
    auth: AuthSettings = pd.Field(default_factory=AuthSettings)
    limits: lim.LimitsConfig = pd.Field(default_factory=lim.LimitsConfig)
    observability: ObservabilitySettings = ObservabilitySettings()
    features: FeatureFlags = pd.Field(default_factory=FeatureFlags)

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[pds.BaseSettings],
        init_settings: _Src,
        env_settings: _Src,
        dotenv_settings: _Src,
        file_secret_settings: _Src,
    ) -> tuple[_Src, ...]:
        srcs = (init_settings, env_settings, dotenv_settings)
        return (*(_FlatSrc(settings_cls, s) for s in srcs), file_secret_settings)

    @pd.model_validator(mode="after")
    def _validate_environment_invariants(self) -> Settings:
        if self.app_env in ("production", "staging"):
            if self.auth.dev_single_user_bypass:
                raise ValueError("DEV_SINGLE_USER_BYPASS is forbidden in prod/staging")
        if self.app_env != "production":
            return self
        p = self.llm.primary_provider
        lk = "OPENAI_API_KEY" if p == "openai-compat" else f"{p.upper()}_API_KEY"
        sbx = {"e2b": ("E2B_API_KEY",), "fly": ("FLY_API_TOKEN", "FLY_APP_NAME")}
        req: dict[str, Any] = {
            "JWT_SECRET": self.auth.jwt_secret,
            "SANDBOX_TOKEN_SECRET": self.sandbox.token_secret,
            "S3_ACCESS_KEY_ID": self.s3.access_key_id,
            "S3_SECRET_ACCESS_KEY": self.s3.secret_access_key,
            lk: getattr(self.llm, lk.lower()),
        }
        for k in sbx.get(self.sandbox.provider, ()):
            req[k] = getattr(self.sandbox, k.lower())
        if miss := sec.find_missing_values(req):
            raise ValueError(f"Missing required prod secrets: {', '.join(miss)}")
        return self

    def model_catalog(self) -> mc.ModelCatalog:
        """Return the loaded LLM model catalog."""
        return mc.load_model_catalog()

    def secrets_bundle(self) -> sec.SecretsConfig:
        """Collect all configured SecretStr values into a redaction-safe bundle."""
        return sec.SecretsConfig.from_settings(self)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide cached Settings instance."""
    return Settings()


def clear_settings_cache() -> None:
    """Clear the cached Settings instance (primarily for test isolation)."""
    get_settings.cache_clear()
