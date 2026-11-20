"""Unit tests for grouped Settings, env loading, defaults, and fail-fast checks.

Target: packages/config/settings.py and packages/config/__init__.py.
Constraints: Isolates env vars with monkeypatch; validates prod fail-fast & defaults.
"""

from __future__ import annotations

from collections.abc import Iterator
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from packages.config import Settings, clear_settings_cache, get_settings
from packages.config.model_catalog import ModelRole

pytestmark = pytest.mark.unit


def _settings(**kwargs: Any) -> Settings:
    """Construct Settings with keyword overrides for strict mypy test compatibility."""
    return Settings(**kwargs)


_ENV_KEYS_TO_CLEAR = (
    "APP_ENV",
    "DATABASE_URL",
    "REDIS_URL",
    "SANDBOX_PROVIDER",
    "SEARXNG_URL",
    "SEARXNG_LANG",
    "SEARXNG_CATEGORIES",
    "DEFAULT_LOCALE",
    "DEV_SINGLE_USER_BYPASS",
    "JWT_SECRET",
    "SANDBOX_TOKEN_SECRET",
    "S3_ACCESS_KEY_ID",
    "S3_SECRET_ACCESS_KEY",
    "ANTHROPIC_API_KEY",
    "GEMINI_API_KEY",
    "OPENAI_API_KEY",
    "E2B_API_KEY",
    "FLY_API_TOKEN",
    "FLY_APP_NAME",
    "DEFAULT_TASK_BUDGET_USD",
    "DEFAULT_TASK_MAX_STEPS",
    "DEFAULT_TASK_MAX_SECONDS",
    "CORS_ORIGINS",
)


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    clear_settings_cache()
    for key in _ENV_KEYS_TO_CLEAR:
        monkeypatch.delenv(key, raising=False)
    yield
    clear_settings_cache()


def test_missing_database_url_raises_clear_error() -> None:
    """Startup fails fast with a clear DATABASE_URL error when unset or blank."""
    with pytest.raises(ValidationError, match="DATABASE_URL"):
        _settings(_env_file=None)

    with pytest.raises(ValidationError, match="DATABASE_URL"):
        _settings(_env_file=None, database_url="   ")


def test_defaults_match_confirmed_architecture_choices(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Defaults match Docker sandbox, SearXNG None, Thai locale, and Cost Guard."""
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+asyncpg://manus:db-pass-xyz-999@localhost:5432/app",
    )
    settings = _settings(_env_file=None)

    assert settings.app_env == "development"
    assert settings.default_locale == "th"
    assert settings.sandbox.provider == "docker"
    assert settings.search.searxng_url is None
    assert settings.search.searxng_lang == "th-TH"
    assert settings.search.searxng_categories == "general"
    assert settings.auth.dev_single_user_bypass is False
    assert settings.limits.default_task_budget_usd == Decimal("1.00")
    assert settings.limits.default_task_max_steps == 80
    assert settings.limits.default_task_max_seconds == 1800
    assert settings.features.browser is True
    assert settings.features.deploy_site is False
    assert "db-pass-xyz-999" not in repr(settings)
    assert settings.llm.model_for_role(ModelRole.planner).id == "claude-sonnet-4-6"


def test_env_and_dotenv_loading_and_field_validation(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Dotenv/env vars bind across groups and reject invalid values."""
    env_file = tmp_path / ".env.test"
    env_file.write_text(
        "\n".join(
            [
                "DATABASE_URL=postgresql+asyncpg://manus@localhost:5432/manus_test",
                "SANDBOX_PROVIDER=e2b",
                "SEARXNG_URL=http://searxng:8080",
                "SEARXNG_LANG=en-US",
                "SEARXNG_CATEGORIES=general,news",
                "DEFAULT_LOCALE=en",
                "DEV_SINGLE_USER_BYPASS=true",
                "CORS_ORIGINS=http://localhost:3000,https://app.example.com",
                "FEATURE_DEPLOY_SITE_ENABLED=true",
                "DEFAULT_TASK_BUDGET_USD=2.50",
                "DEFAULT_TASK_MAX_STEPS=100",
                "DEFAULT_TASK_MAX_SECONDS=2400",
            ]
        ),
        encoding="utf-8",
    )
    settings = _settings(_env_file=env_file)
    assert settings.sandbox.provider == "e2b"
    assert str(settings.search.searxng_url) == "http://searxng:8080/"
    assert settings.search.searxng_lang == "en-US"
    assert settings.search.searxng_categories == "general,news"
    assert settings.default_locale == "en"
    assert settings.auth.dev_single_user_bypass is True
    assert settings.cors_origins == [
        "http://localhost:3000",
        "https://app.example.com",
    ]
    assert settings.features.deploy_site is True
    assert settings.limits.default_task_budget_usd == Decimal("2.50")
    assert settings.limits.default_task_max_steps == 100
    assert settings.limits.default_task_max_seconds == 2400

    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://manus@localhost:5432/db")
    monkeypatch.setenv("SEARXNG_URL", "")
    assert _settings(_env_file=None).search.searxng_url is None

    monkeypatch.setenv("SANDBOX_PROVIDER", "invalid-provider")
    with pytest.raises(ValidationError):
        _settings(_env_file=None)
    monkeypatch.setenv("SANDBOX_PROVIDER", "docker")

    monkeypatch.setenv("DEFAULT_LOCALE", "fr")
    with pytest.raises(ValidationError):
        _settings(_env_file=None)
    monkeypatch.setenv("DEFAULT_LOCALE", "th")

    monkeypatch.setenv("SEARXNG_URL", "ftp://not-http.local")
    with pytest.raises(ValidationError):
        _settings(_env_file=None)


def test_production_validation_rejects_bypass_and_missing_secrets(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Production forbids DEV_SINGLE_USER_BYPASS and requires critical secrets."""
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://manus@db:5432/prod")
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("DEV_SINGLE_USER_BYPASS", "true")
    with pytest.raises(ValidationError, match="DEV_SINGLE_USER_BYPASS"):
        _settings(_env_file=None)

    monkeypatch.setenv("DEV_SINGLE_USER_BYPASS", "false")
    with pytest.raises(ValidationError, match="JWT_SECRET"):
        _settings(_env_file=None)

    monkeypatch.setenv("JWT_SECRET", "prod-jwt-signing-secret-value")
    monkeypatch.setenv("SANDBOX_TOKEN_SECRET", "prod-sandbox-hmac-secret-value")
    monkeypatch.setenv("S3_ACCESS_KEY_ID", "prod-s3-key-id")
    monkeypatch.setenv("S3_SECRET_ACCESS_KEY", "prod-s3-secret-key")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-prod-key-value")
    prod = _settings(_env_file=None)
    assert prod.app_env == "production"
    assert "sk-ant-prod-key-value" not in repr(prod)
    assert "sk-ant-prod-key-value" in prod.secrets_bundle().non_empty_values()

    monkeypatch.setenv("SANDBOX_PROVIDER", "e2b")
    with pytest.raises(ValidationError, match="E2B_API_KEY"):
        _settings(_env_file=None)


def test_get_settings_returns_cached_instance(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """get_settings() caches Settings until clear_settings_cache() is called."""
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://manus@localhost:5432/one")
    first = get_settings()
    second = get_settings()
    assert first is second

    clear_settings_cache()
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://manus@localhost:5432/two")
    third = get_settings()
    assert third is not first
    assert third.db.url.endswith("/two")
