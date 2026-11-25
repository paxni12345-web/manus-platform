"""API key management CLI subcommands (``agent keys create|list|revoke``)."""

from __future__ import annotations

import argparse
import json
from typing import Any, TextIO

import httpx

from apps.cli.commands.config import load_config
from apps.cli.commands.login import resolve_auth_token


def _headers() -> dict[str, str]:
    tok = resolve_auth_token()
    return {"Authorization": f"Bearer {tok}"} if tok else {}


def register_parser(subparsers: Any) -> None:
    """Register ``agent keys`` subcommands."""
    p = subparsers.add_parser("keys", help="Manage API keys.")
    sub = p.add_subparsers(dest="keys_action", required=True)

    p_create = sub.add_parser("create", help="Create a new API key.")
    p_create.add_argument("name")
    p_create.add_argument("--scope", action="append", dest="scopes", default=None)
    p_create.set_defaults(handler=handle_create)

    p_list = sub.add_parser("list", help="List API keys.")
    p_list.set_defaults(handler=handle_list)

    p_revoke = sub.add_parser("revoke", help="Revoke an API key.")
    p_revoke.add_argument("key_id")
    p_revoke.set_defaults(handler=handle_revoke)


def handle_create(ns: argparse.Namespace, out: TextIO) -> int:
    """Mint a new API key via ``POST /v1/api-keys``."""
    cfg = load_config()
    body: dict[str, Any] = {"name": ns.name}
    if ns.scopes:
        body["scopes"] = list(ns.scopes)
    with httpx.Client(base_url=cfg.api_url.rstrip("/"), timeout=15.0) as client:
        resp = client.post("/v1/api-keys", json=body, headers=_headers())
        resp.raise_for_status()
        out.write(json.dumps(resp.json(), indent=2) + "\n")
    return 0


def handle_list(ns: argparse.Namespace, out: TextIO) -> int:
    """List API keys via ``GET /v1/api-keys``."""
    _ = ns
    cfg = load_config()
    with httpx.Client(base_url=cfg.api_url.rstrip("/"), timeout=15.0) as client:
        resp = client.get("/v1/api-keys", headers=_headers())
        resp.raise_for_status()
        out.write(json.dumps(resp.json(), indent=2) + "\n")
    return 0


def handle_revoke(ns: argparse.Namespace, out: TextIO) -> int:
    """Revoke an API key via ``DELETE /v1/api-keys/{key_id}``."""
    cfg = load_config()
    with httpx.Client(base_url=cfg.api_url.rstrip("/"), timeout=15.0) as client:
        resp = client.delete(f"/v1/api-keys/{ns.key_id}", headers=_headers())
        resp.raise_for_status()
        out.write(json.dumps(resp.json(), indent=2) + "\n")
    return 0
