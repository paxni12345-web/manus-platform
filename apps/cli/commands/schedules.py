"""Cron schedule CLI subcommands (``agent schedules create|list|pause|run``)."""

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
    """Register ``agent schedules`` subcommands."""
    p = subparsers.add_parser("schedules", help="Manage scheduled tasks.")
    sub = p.add_subparsers(dest="schedules_action", required=True)

    p_create = sub.add_parser("create", help="Create a cron schedule.")
    p_create.add_argument("--name", required=True)
    p_create.add_argument("--cron", required=True)
    p_create.add_argument("--prompt", required=True)
    p_create.add_argument("--timezone", default="Asia/Bangkok")
    p_create.set_defaults(handler=handle_create)

    p_list = sub.add_parser("list", help="List schedules.")
    p_list.set_defaults(handler=handle_list)

    p_pause = sub.add_parser("pause", help="Pause a schedule.")
    p_pause.add_argument("schedule_id")
    p_pause.set_defaults(handler=handle_pause)

    p_run = sub.add_parser("run", help="Trigger a schedule immediately.")
    p_run.add_argument("schedule_id")
    p_run.set_defaults(handler=handle_run)


def handle_create(ns: argparse.Namespace, out: TextIO) -> int:
    """Create a schedule via ``POST /v1/schedules``."""
    cfg = load_config()
    body = {
        "name": ns.name,
        "cron_expr": ns.cron,
        "prompt": ns.prompt,
        "timezone": ns.timezone,
    }
    with httpx.Client(base_url=cfg.api_url.rstrip("/"), timeout=15.0) as client:
        resp = client.post("/v1/schedules", json=body, headers=_headers())
        resp.raise_for_status()
        out.write(json.dumps(resp.json(), indent=2) + "\n")
    return 0


def handle_list(ns: argparse.Namespace, out: TextIO) -> int:
    """List schedules via ``GET /v1/schedules``."""
    _ = ns
    cfg = load_config()
    with httpx.Client(base_url=cfg.api_url.rstrip("/"), timeout=15.0) as client:
        resp = client.get("/v1/schedules", headers=_headers())
        resp.raise_for_status()
        out.write(json.dumps(resp.json(), indent=2) + "\n")
    return 0


def handle_pause(ns: argparse.Namespace, out: TextIO) -> int:
    """Pause a schedule via ``POST /v1/schedules/{schedule_id}/pause``."""
    cfg = load_config()
    with httpx.Client(base_url=cfg.api_url.rstrip("/"), timeout=15.0) as client:
        resp = client.post(f"/v1/schedules/{ns.schedule_id}/pause", headers=_headers())
        resp.raise_for_status()
        out.write(json.dumps(resp.json(), indent=2) + "\n")
    return 0


def handle_run(ns: argparse.Namespace, out: TextIO) -> int:
    """Run a schedule immediately via ``POST /v1/schedules/{schedule_id}/run``."""
    cfg = load_config()
    with httpx.Client(base_url=cfg.api_url.rstrip("/"), timeout=15.0) as client:
        resp = client.post(f"/v1/schedules/{ns.schedule_id}/run", headers=_headers())
        resp.raise_for_status()
        out.write(json.dumps(resp.json(), indent=2) + "\n")
    return 0
