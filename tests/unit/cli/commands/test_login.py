"""Unit tests for apps/cli/commands/login.py device flow and secret store."""

from __future__ import annotations

import argparse
from io import StringIO
from pathlib import Path

import httpx
import pytest
import respx

from apps.cli.commands.config import CliConfig
from apps.cli.commands.login import (
    ACCOUNT_NAME,
    SERVICE_NAME,
    FileSecretStore,
    handle_login,
    register_parser,
    resolve_auth_token,
)


def test_file_secret_store_roundtrip_and_env_token(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = FileSecretStore(path=tmp_path / "creds.json")
    assert store.get_secret(SERVICE_NAME, ACCOUNT_NAME) is None

    store.set_secret(SERVICE_NAME, ACCOUNT_NAME, "tok-123")
    assert store.get_secret(SERVICE_NAME, ACCOUNT_NAME) == "tok-123"

    monkeypatch.setenv("IRIS_API_KEY", "env-tok")
    assert resolve_auth_token(store) == "env-tok"
    monkeypatch.delenv("IRIS_API_KEY")
    assert resolve_auth_token(store) == "tok-123"

    store.delete_secret(SERVICE_NAME, ACCOUNT_NAME)
    assert store.get_secret(SERVICE_NAME, ACCOUNT_NAME) is None


@respx.mock
def test_handle_login_token_and_device_code_timeout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = FileSecretStore(path=tmp_path / "creds.json")
    monkeypatch.setattr("apps.cli.commands.login.get_secret_store", lambda: store)
    monkeypatch.setattr(
        "apps.cli.commands.login.load_config",
        lambda: CliConfig(api_url="https://api.cli.test"),
    )
    monkeypatch.setattr("apps.cli.commands.login.time.sleep", lambda _: None)

    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    register_parser(sub)

    out = StringIO()
    ns_tok = parser.parse_args(["login", "--token", "sk-manual"])
    assert handle_login(ns_tok, out) == 0
    assert store.get_secret(SERVICE_NAME, ACCOUNT_NAME) == "sk-manual"

    respx.post("https://api.cli.test/v1/auth/device/code").mock(
        return_value=httpx.Response(
            200,
            json={
                "device_code": "dev-1",
                "user_code": "ABCD-1234",
                "verification_uri": "https://auth.cli.test",
                "interval": 0.0,
            },
        )
    )
    respx.post("https://api.cli.test/v1/auth/device/token").mock(
        return_value=httpx.Response(400, json={"error": "expired_token"})
    )

    out_timeout = StringIO()
    ns_dev = parser.parse_args(["login"])
    assert handle_login(ns_dev, out_timeout) == 1
    assert "ABCD-1234" in out_timeout.getvalue()
    assert "Login timed out." in out_timeout.getvalue()
