"""Device-flow login and pluggable credential storage (``agent login``)."""

from __future__ import annotations

import argparse
import importlib
import json
import os
import time
from pathlib import Path
from typing import Any, Protocol, TextIO

import httpx

from apps.cli.commands.config import config_dir, load_config

SERVICE_NAME = "manus-agent-cli"
ACCOUNT_NAME = "api-token"  # noqa: S105


class SecretStore(Protocol):
    """Protocol for persisting CLI authentication credentials."""

    def get_secret(self, service: str, account: str) -> str | None: ...

    def set_secret(self, service: str, account: str, value: str) -> None: ...

    def delete_secret(self, service: str, account: str) -> None: ...


class KeyringSecretStore:
    """Secret store backed by an optional ``keyring`` module."""

    def __init__(self, module: Any) -> None:
        self._kr = module

    def get_secret(self, service: str, account: str) -> str | None:
        val = self._kr.get_password(service, account)
        return str(val) if val else None

    def set_secret(self, service: str, account: str, value: str) -> None:
        self._kr.set_password(service, account, value)

    def delete_secret(self, service: str, account: str) -> None:
        self._kr.delete_password(service, account)


class FileSecretStore:
    """Restrictive-mode (``0o600``) JSON fallback secret store."""

    def __init__(self, path: Path | None = None) -> None:
        self._path = path or (config_dir() / "credentials.json")

    def _read_all(self) -> dict[str, str]:
        if not self._path.exists():
            return {}
        raw = json.loads(self._path.read_text(encoding="utf-8"))
        return {str(k): str(v) for k, v in raw.items()} if isinstance(raw, dict) else {}

    def _write_all(self, data: dict[str, str]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(data, indent=2) + "\n"
        fd = os.open(self._path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
            os.write(fd, payload.encode("utf-8"))
        finally:
            os.close(fd)

    def get_secret(self, service: str, account: str) -> str | None:
        return self._read_all().get(f"{service}:{account}")

    def set_secret(self, service: str, account: str, value: str) -> None:
        data = self._read_all()
        data[f"{service}:{account}"] = value
        self._write_all(data)

    def delete_secret(self, service: str, account: str) -> None:
        data = self._read_all()
        if f"{service}:{account}" in data:
            del data[f"{service}:{account}"]
            self._write_all(data)


def get_secret_store(fallback_path: Path | None = None) -> SecretStore:
    """Return ``KeyringSecretStore`` if ``keyring`` is available, else file store."""
    try:
        kr = importlib.import_module("keyring")
        if hasattr(kr, "get_password") and hasattr(kr, "set_password"):
            return KeyringSecretStore(kr)
    except ImportError:
        pass
    return FileSecretStore(path=fallback_path)


def resolve_auth_token(store: SecretStore | None = None) -> str:
    """Resolve bearer token from environment or configured secret store."""
    env_tok = os.environ.get("IRIS_API_KEY", "").strip()
    if env_tok:
        return env_tok
    active_store = store or get_secret_store()
    return active_store.get_secret(SERVICE_NAME, ACCOUNT_NAME) or ""


def register_parser(subparsers: Any) -> None:
    """Register ``agent login`` subcommand."""
    p = subparsers.add_parser(
        "login", help="Authenticate via device flow or API token."
    )
    p.add_argument("--token", help="Store an explicit API token non-interactively.")
    p.add_argument("--api-url", help="Override API base URL.")
    p.set_defaults(handler=handle_login)


def handle_login(ns: argparse.Namespace, out: TextIO) -> int:
    """Execute device-code login or store a provided token in the secret store."""
    store = get_secret_store()
    if ns.token:
        store.set_secret(SERVICE_NAME, ACCOUNT_NAME, str(ns.token).strip())
        out.write("Credentials saved.\n")
        return 0

    cfg = load_config()
    base_url = (ns.api_url or cfg.api_url).rstrip("/")
    with httpx.Client(base_url=base_url, timeout=15.0) as client:
        start = client.post("/v1/auth/device/code")
        start.raise_for_status()
        data = start.json()
        device_code = str(data["device_code"])
        user_code = str(data.get("user_code", ""))
        verify_url = str(data.get("verification_uri", base_url))
        interval = float(data.get("interval", 2.0))
        out.write(f"Open {verify_url} and enter code: {user_code}\n")

        for _ in range(60):
            poll = client.post(
                "/v1/auth/device/token", json={"device_code": device_code}
            )
            if poll.status_code == 200:
                tok = str(poll.json()["access_token"])
                store.set_secret(SERVICE_NAME, ACCOUNT_NAME, tok)
                out.write("Login successful.\n")
                return 0
            time.sleep(interval)

    out.write("Login timed out.\n")
    return 1
