"""Unit tests for SecretStr loading, redaction, and safe repr/str behavior.

Target: packages/config/secrets.py.
Constraints: Verifies plaintext secrets never appear in repr, str, JSON, or errors.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import SecretStr, ValidationError

from packages.config.secrets import (
    REDACTED_MASK,
    EnvSecretLoader,
    SecretsConfig,
    has_secret,
    load_secret_from_env,
    mask_secret,
    redact_url_credentials,
    reveal_secret,
)

pytestmark = pytest.mark.unit


def test_secrets_config_repr_str_json_and_summary_never_leak_values() -> None:
    """repr(), str(), JSON dump, and summary must mask every secret value."""
    plaintext_jwt = "super-sensitive-jwt-signing-value-98765"
    plaintext_key = "sk-ant-api03-very-secret-key-xyz"
    bundle = SecretsConfig(
        jwt_secret=SecretStr(plaintext_jwt),
        anthropic_api_key=SecretStr(plaintext_key),
        openai_api_key=SecretStr("   "),
    )

    assert plaintext_jwt not in repr(bundle)
    assert plaintext_key not in repr(bundle)
    assert plaintext_jwt not in str(bundle)
    assert plaintext_key not in str(bundle)
    assert plaintext_jwt not in bundle.model_dump_json()
    assert plaintext_key not in bundle.model_dump_json()
    assert bundle.openai_api_key is None

    summary = bundle.redacted_summary()
    assert summary["jwt_secret"] == "<set>"
    assert summary["anthropic_api_key"] == "<set>"
    assert summary["openai_api_key"] == "<unset>"
    assert bundle.non_empty_values() == (plaintext_jwt, plaintext_key)


def test_load_secret_from_env_and_file_mount(tmp_path: Path) -> None:
    """EnvSecretLoader supports env strings, blank-to-None, and *_FILE mounts."""
    secret_file = tmp_path / "jwt.secret"
    secret_file.write_text("file-mounted-secret-value\n", encoding="utf-8")

    env = {
        "ANTHROPIC_API_KEY": "sk-ant-from-env",
        "OPENAI_API_KEY": "   ",
        "JWT_SECRET_FILE": str(secret_file),
    }
    loader = EnvSecretLoader(environ=env)

    anthropic = loader.require_secret("ANTHROPIC_API_KEY")
    assert reveal_secret(anthropic) == "sk-ant-from-env"
    assert "sk-ant-from-env" not in repr(anthropic)
    assert loader.get_secret("OPENAI_API_KEY") is None
    jwt_loaded = loader.get_secret("JWT_SECRET")
    assert reveal_secret(jwt_loaded) == "file-mounted-secret-value"

    with pytest.raises(ValueError, match="MISSING_KEY"):
        loader.require_secret("MISSING_KEY")

    bundle = SecretsConfig.from_env(environ=env)
    assert reveal_secret(bundle.jwt_secret) == "file-mounted-secret-value"
    assert has_secret(bundle.anthropic_api_key) is True
    assert has_secret(bundle.openai_api_key) is False


def test_load_secret_missing_file_raises_without_leaking(tmp_path: Path) -> None:
    """Missing *_FILE secret path raises a clear ValueError naming only the env var."""
    missing = tmp_path / "does_not_exist.txt"
    with pytest.raises(ValueError, match="JWT_SECRET_FILE"):
        load_secret_from_env("JWT_SECRET", environ={"JWT_SECRET_FILE": str(missing)})


def test_mask_secret_and_redact_url_credentials() -> None:
    """mask_secret and redact_url_credentials conceal passwords safely."""
    assert mask_secret("my-secret-value") == REDACTED_MASK
    assert mask_secret(SecretStr("another-secret")) == REDACTED_MASK
    assert mask_secret("") == ""
    assert mask_secret(None) == ""

    dsn = "postgresql+asyncpg://manus:myStrongPass123@db.internal:5432/manus_db"
    redacted = redact_url_credentials(dsn)
    assert "myStrongPass123" not in redacted
    assert redacted == "postgresql+asyncpg://manus:***@db.internal:5432/manus_db"
    assert redact_url_credentials("postgresql+asyncpg://manus@localhost:5432/db") == (
        "postgresql+asyncpg://manus@localhost:5432/db"
    )

    with pytest.raises(ValidationError):
        SecretsConfig(jwt_secret=12345)  # type: ignore[arg-type]
