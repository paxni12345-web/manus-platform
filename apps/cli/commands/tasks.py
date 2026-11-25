"""Task management CLI subcommands (``agent tasks list|get|cancel|watch``)."""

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
    """Register ``agent tasks`` subcommands."""
    p = subparsers.add_parser("tasks", help="Manage and inspect agent tasks.")
    sub = p.add_subparsers(dest="tasks_action", required=True)

    p_list = sub.add_parser("list", help="List recent tasks.")
    p_list.add_argument("--status", default=None)
    p_list.add_argument("--limit", type=int, default=20)
    p_list.set_defaults(handler=handle_list)

    p_get = sub.add_parser("get", help="Get task details.")
    p_get.add_argument("task_id")
    p_get.set_defaults(handler=handle_get)

    p_cancel = sub.add_parser("cancel", help="Cancel a running task.")
    p_cancel.add_argument("task_id")
    p_cancel.set_defaults(handler=handle_cancel)

    p_watch = sub.add_parser("watch", help="Stream live task events.")
    p_watch.add_argument("task_id")
    p_watch.set_defaults(handler=handle_watch)


def handle_list(ns: argparse.Namespace, out: TextIO) -> int:
    """List tasks from ``GET /v1/tasks``."""
    cfg = load_config()
    params: dict[str, Any] = {"limit": ns.limit}
    if ns.status:
        params["status"] = ns.status
    with httpx.Client(base_url=cfg.api_url.rstrip("/"), timeout=15.0) as client:
        resp = client.get("/v1/tasks", params=params, headers=_headers())
        resp.raise_for_status()
        out.write(json.dumps(resp.json(), indent=2) + "\n")
    return 0


def handle_get(ns: argparse.Namespace, out: TextIO) -> int:
    """Fetch a task from ``GET /v1/tasks/{task_id}``."""
    cfg = load_config()
    with httpx.Client(base_url=cfg.api_url.rstrip("/"), timeout=15.0) as client:
        resp = client.get(f"/v1/tasks/{ns.task_id}", headers=_headers())
        resp.raise_for_status()
        out.write(json.dumps(resp.json(), indent=2) + "\n")
    return 0


def handle_cancel(ns: argparse.Namespace, out: TextIO) -> int:
    """Cancel a task via ``POST /v1/tasks/{task_id}/cancel``."""
    cfg = load_config()
    with httpx.Client(base_url=cfg.api_url.rstrip("/"), timeout=15.0) as client:
        resp = client.post(f"/v1/tasks/{ns.task_id}/cancel", headers=_headers())
        resp.raise_for_status()
        out.write(json.dumps(resp.json(), indent=2) + "\n")
    return 0


def handle_watch(ns: argparse.Namespace, out: TextIO) -> int:
    """Stream SSE events for a task until completion or EOF."""
    cfg = load_config()
    headers = {**_headers(), "Accept": "text/event-stream"}
    with httpx.Client(
        base_url=cfg.api_url.rstrip("/"), timeout=httpx.Timeout(30.0, read=None)
    ) as client:
        with client.stream(
            "GET", f"/v1/tasks/{ns.task_id}/events", headers=headers
        ) as resp:
            resp.raise_for_status()
            for line in resp.iter_lines():
                if line:
                    out.write(line + "\n")
                    out.flush()
    return 0
