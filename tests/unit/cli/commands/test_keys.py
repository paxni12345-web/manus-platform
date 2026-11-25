"""Unit tests for apps/cli/commands/keys.py CLI subcommands."""

from __future__ import annotations

import argparse
import json
from io import StringIO

import httpx
import pytest
import respx

from apps.cli.commands.config import CliConfig
from apps.cli.commands.keys import (
    handle_create,
    handle_list,
    handle_revoke,
    register_parser,
)


@respx.mock
def test_keys_cli_create_shows_secret_once_and_list_revoke(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    base = "https://api.cli.test"
    monkeypatch.setattr(
        "apps.cli.commands.keys.load_config", lambda: CliConfig(api_url=base)
    )
    monkeypatch.setattr("apps.cli.commands.keys.resolve_auth_token", lambda: "tok-test")

    respx.post(f"{base}/v1/api-keys").mock(
        return_value=httpx.Response(
            200,
            json={"id": "k1", "name": "ci", "key": "sk-live-secret-once"},
        )
    )
    respx.get(f"{base}/v1/api-keys").mock(
        return_value=httpx.Response(
            200, json=[{"id": "k1", "name": "ci", "prefix": "sk-live"}]
        )
    )
    respx.delete(f"{base}/v1/api-keys/k1").mock(
        return_value=httpx.Response(200, json={"ok": True})
    )

    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    register_parser(sub)

    out_create = StringIO()
    ns_create = parser.parse_args(["keys", "create", "ci", "--scope", "tasks:read"])
    assert handle_create(ns_create, out_create) == 0
    created = json.loads(out_create.getvalue())
    assert created["key"] == "sk-live-secret-once"

    out_list = StringIO()
    assert handle_list(parser.parse_args(["keys", "list"]), out_list) == 0
    listed = json.loads(out_list.getvalue())
    assert "key" not in listed[0]

    out_revoke = StringIO()
    assert handle_revoke(parser.parse_args(["keys", "revoke", "k1"]), out_revoke) == 0
    assert json.loads(out_revoke.getvalue())["ok"] is True
