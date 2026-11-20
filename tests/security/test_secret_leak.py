"""Security tests ensuring system secrets never leak into sandbox, logs, or tools."""

from __future__ import annotations

from pydantic import SecretStr

from packages.contracts.common import TaskId
from packages.contracts.sandbox import SandboxSpec
from packages.observability.logging import redact_text_secrets, register_secret_values
from packages.sandbox.providers.docker import build_docker_run_kwargs
from packages.security.secret_scrubber import (
    SecretScrubber,
    scrub_secrets,
    scrub_structure,
)

FAKE_SECRETS = (
    "sk-ant-api03-verysecretkeyvalue12345",
    "sk-proj-openaivalue1234567890abcd",
    "ghp_1234567890abcdefghijklmnopqr",
    "AKIAIOSFODNN7EXAMPLE",
    "postgresql+asyncpg://appuser:SuperDbPass99@postgres:5432/manus",
    "redis://:SuperRedisPass99@redis:6379/0",
    "http://searxng:8080/internal-search-endpoint",
)


def test_sandbox_container_env_filters_host_secrets() -> None:
    """`build_docker_run_kwargs` strips host DB/Redis/LLM/SearXNG secret env vars."""
    spec = SandboxSpec(
        image="manus/sandbox:latest",
        env={
            "ANTHROPIC_API_KEY": FAKE_SECRETS[0],
            "OPENAI_API_KEY": FAKE_SECRETS[1],
            "DATABASE_URL": FAKE_SECRETS[4],
            "REDIS_URL": FAKE_SECRETS[5],
            "SEARXNG_URL": FAKE_SECRETS[6],
            "JWT_SECRET": "jwt-super-secret",
            "S3_SECRET_ACCESS_KEY": "minio-secret",
            "SANDBOX_SAFE_FLAG": "1",
        },
    )
    kwargs = build_docker_run_kwargs(
        "01ARZ3NDEKTSV4RRFFQ69G5FAV",
        TaskId("01ARZ3NDEKTSV4RRFFQ69G5FAW"),
        spec,
        auth_token="ephemeral-sandbox-token",
    )
    env = kwargs["environment"]
    for blocked_key in (
        "ANTHROPIC_API_KEY",
        "OPENAI_API_KEY",
        "DATABASE_URL",
        "REDIS_URL",
        "SEARXNG_URL",
        "JWT_SECRET",
        "S3_SECRET_ACCESS_KEY",
    ):
        assert blocked_key not in env
    assert env["SANDBOX_SAFE_FLAG"] == "1"
    serialized_env = str(env)
    for secret in FAKE_SECRETS:
        assert secret not in serialized_env


def test_secret_scrubber_and_observability_redact_logs_and_tool_outputs() -> None:
    """Logs, tool payloads, events, and DSNs redact all sensitive credentials."""
    scrubber = SecretScrubber(
        searxng_url=FAKE_SECRETS[6],
        extra_secrets=["custom-internal-bearer-token"],
    )
    stdout_line = (
        f"key={FAKE_SECRETS[0]} db={FAKE_SECRETS[4]} "
        f"redis={FAKE_SECRETS[5]} searx={FAKE_SECRETS[6]} "
        f"gh={FAKE_SECRETS[2]} aws={FAKE_SECRETS[3]}"
    )
    jwt_val = SecretStr("eyJhbGciOiJIUzI1NiJ9.aaa.bbb").get_secret_value()
    payload = {
        "stdout": stdout_line,
        "headers": {"Authorization": f"Bearer {jwt_val}"},
        "pem": (
            "-----BEGIN PRIVATE KEY-----\nMIIEvQIBADANBgkqhkiG9w0BAQEFAASCBKcwggSj\n"
            "-----END PRIVATE KEY-----"
        ),
    }

    scrubbed_struct = scrub_structure(
        payload,
        searxng_url=FAKE_SECRETS[6],
        extra_secrets=["custom-internal-bearer-token"],
    )
    scrubbed_text = scrubber.scrub_text(stdout_line)
    rendered = str(scrubbed_struct)
    for secret in (
        *FAKE_SECRETS,
        "SuperDbPass99",
        "SuperRedisPass99",
        "MIIEvQIBADANBg",
    ):
        assert secret not in rendered
        assert secret not in scrubbed_text
    assert "eyJhbGciOiJIUzI1NiJ9" not in rendered

    register_secret_values(["super-runtime-secret-xyz"])
    log_line = redact_text_secrets(
        f"Connecting {FAKE_SECRETS[4]} {FAKE_SECRETS[0]} super-runtime-secret-xyz"
    )
    assert "SuperDbPass99" not in log_line
    assert FAKE_SECRETS[0] not in log_line
    assert "super-runtime-secret-xyz" not in log_line
    assert "postgresql+asyncpg://appuser:" in log_line
    assert scrub_secrets("api_key=my_hidden_key_value") != "api_key=my_hidden_key_value"
