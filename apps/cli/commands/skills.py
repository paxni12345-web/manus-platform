"""Skill management CLI subcommands (``agent skills list|install``)."""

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
    """Register ``agent skills`` subcommands."""
    p = subparsers.add_parser("skills", help="List or install agent skills.")
    sub = p.add_subparsers(dest="skills_action", required=True)

    p_list = sub.add_parser("list", help="List installed skills.")
    p_list.set_defaults(handler=handle_list)

    p_install = sub.add_parser("install", help="Install a skill.")
    p_install.add_argument("name")
    p_install.add_argument("--description", default="User-installed skill")
    p_install.add_argument(
        "--permission", action="append", dest="permissions", default=[]
    )
    p_install.set_defaults(handler=handle_install)


def handle_list(ns: argparse.Namespace, out: TextIO) -> int:
    """List installed skills via ``GET /v1/skills``."""
    _ = ns
    cfg = load_config()
    with httpx.Client(base_url=cfg.api_url.rstrip("/"), timeout=15.0) as client:
        resp = client.get("/v1/skills", headers=_headers())
        resp.raise_for_status()
        out.write(json.dumps(resp.json(), indent=2) + "\n")
    return 0


def handle_install(ns: argparse.Namespace, out: TextIO) -> int:
    """Install a skill via ``POST /v1/skills/install``."""
    cfg = load_config()
    body = {
        "name": ns.name,
        "description": ns.description,
        "permissions": list(ns.permissions),
    }
    with httpx.Client(base_url=cfg.api_url.rstrip("/"), timeout=15.0) as client:
        resp = client.post("/v1/skills/install", json=body, headers=_headers())
        resp.raise_for_status()
        out.write(json.dumps(resp.json(), indent=2) + "\n")
    return 0
