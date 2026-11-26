"""Security test: SDKs never leak raw API keys in repr, logs, or exceptions."""

from __future__ import annotations

import importlib
import logging
import sys
from pathlib import Path

import httpx
import pytest

_SDK_PY_ROOT = Path(__file__).resolve().parents[2] / "packages" / "sdk-python"


@pytest.mark.security
def test_python_sdk_never_leaks_api_key_in_repr_logs_or_errors(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Client repr, HTTP errors, and logs must never expose the raw API key."""
    if str(_SDK_PY_ROOT) not in sys.path:
        sys.path.insert(0, str(_SDK_PY_ROOT))

    client_mod = importlib.import_module("agent_sdk.client")
    errors_mod = importlib.import_module("agent_sdk.errors")
    client_cls = client_mod.Client
    redact_key = client_mod._redact_key
    auth_error_cls = errors_mod.AuthenticationError

    secret_key = "manus_live_super_secret_token_987654321"
    redacted = redact_key(secret_key)
    assert secret_key not in redacted
    assert redacted.startswith("manu")

    def _handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            401,
            json={"error": {"code": "AUTH_UNAUTHORIZED", "message": "Invalid key"}},
        )

    transport = httpx.MockTransport(_handler)
    http_client = httpx.Client(transport=transport)
    client = client_cls(
        api_key=secret_key,
        base_url="https://api.example.test",
        http_client=http_client,
    )
    try:
        assert secret_key not in repr(client)
        assert secret_key not in str(client)
        with caplog.at_level(logging.DEBUG):
            with pytest.raises(auth_error_cls) as exc_info:
                client.tasks.list()
        assert secret_key not in str(exc_info.value)
        assert secret_key not in repr(exc_info.value)
        assert secret_key not in caplog.text
    finally:
        http_client.close()
        client.close()


@pytest.mark.security
def test_all_sdk_directories_present_and_free_of_hardcoded_live_keys() -> None:
    """All SDK language directories exist and contain no hardcoded live secret keys."""
    repo_root = Path(__file__).resolve().parents[2]
    sdk_dirs = sorted((repo_root / "packages").glob("sdk-*"))
    assert len(sdk_dirs) >= 8
    for sdk_dir in sdk_dirs:
        for file_path in sdk_dir.rglob("*"):
            if not file_path.is_file() or file_path.suffix in {".png", ".lock"}:
                continue
            if "test" in file_path.name.lower():
                continue
            text = file_path.read_text("utf-8", errors="replace")
            assert "sk_live_" not in text, f"Hardcoded live key in {file_path}"
